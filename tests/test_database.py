"""Tests for the schema, the triggers and the business logic."""
from __future__ import annotations

import unittest
from datetime import date, datetime
from decimal import Decimal

from mysql.connector import Error

from app import config, db, permissions, security, services
from app.services import ServiceError
from app.tables import TABLES, Column

from . import DEMO_PASSWORD, EXPORT_DIR, ensure_database

SIGNAL = 1644  # error number of a SIGNAL raised by a trigger
DUPLICATE = 1062


def setUpModule() -> None:
    ensure_database()


class DatabaseTestCase(unittest.TestCase):
    def assert_sql_error(self, errno: int, sql: str, params=()) -> Error:
        with self.assertRaises(Error) as caught:
            db.execute(sql, params)
        self.assertEqual(caught.exception.errno, errno, caught.exception.msg)
        return caught.exception

    @staticmethod
    def user(employee_id: int):
        return services.get_employee(employee_id)


class SecurityTests(DatabaseTestCase):
    def test_hash_round_trip(self):
        stored = security.hash_password("correct horse")
        self.assertNotIn("correct horse", stored)
        self.assertTrue(security.verify_password("correct horse", stored))
        self.assertFalse(security.verify_password("wrong", stored))
        self.assertFalse(security.verify_password("correct horse", "not-a-hash"))

    def test_same_password_gives_different_hashes(self):
        self.assertNotEqual(security.hash_password("x"), security.hash_password("x"))

    def test_seeded_accounts_can_sign_in(self):
        expected = {
            "Kevin": "Engineer",
            "Hassan": "Engineer",
            "Hui Ming": "Engineer",
            "Syed": "Scrum Master",
            "Darryl": "Project Manager",
            "Nadia Lim": "External Auditor",
        }
        for name, role in expected.items():
            user = services.authenticate(name, DEMO_PASSWORD)
            self.assertIsNotNone(user, name)
            self.assertEqual(user["Role"], role)
            self.assertNotIn("PasswordHash", user)

    def test_wrong_password_or_unknown_name_is_rejected(self):
        self.assertIsNone(services.authenticate("Kevin", "wrong-password"))
        self.assertIsNone(services.authenticate("Nobody", DEMO_PASSWORD))


class SchemaTests(DatabaseTestCase):
    def test_ten_tables_exist(self):
        rows = db.fetch_all(
            "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s",
            (config.settings.database,),
        )
        self.assertEqual(
            sorted(row["TABLE_NAME"] for row in rows),
            sorted([
                "Employee", "Project", "Supplier", "SupplyResources", "SupplyOrder",
                "Equipment", "InitialReport", "MaintenanceRecord", "TechnicalRecord",
                "ExternalAuditExport",
            ]),
        )

    def test_technical_record_references_itself(self):
        rows = db.fetch_all(
            "SELECT COLUMN_NAME, REFERENCED_COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE "
            " WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'TechnicalRecord' "
            "   AND REFERENCED_TABLE_NAME = 'TechnicalRecord'",
            (config.settings.database,),
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["COLUMN_NAME"], "ParentRecordID")
        self.assertEqual(rows[0]["REFERENCED_COLUMN_NAME"], "RecordID")

    def test_third_normal_form_choices(self):
        def columns(table):
            rows = db.fetch_all(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                " WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                (config.settings.database, table),
            )
            return {row["COLUMN_NAME"] for row in rows}

        # Project is reached through the order, and Role already says who is external.
        self.assertNotIn("ProjectID", columns("Equipment"))
        self.assertNotIn("Status", columns("Employee"))

    def test_one_initial_report_per_equipment(self):
        self.assert_sql_error(
            DUPLICATE,
            "INSERT INTO InitialReport (EquipmentID, InspectorID, InspectionDate, "
            "FindingsSummary, ApprovalStatus) VALUES (1, 1, '2026-06-01', 'Again', 'Pending')",
        )

    def test_resource_has_many_suppliers_and_supplier_has_many_resources(self):
        suppliers = db.fetch_one(
            "SELECT COUNT(DISTINCT SupplierID) AS total FROM SupplyOrder WHERE ResourceID = 1"
        )
        resources = db.fetch_one(
            "SELECT COUNT(DISTINCT ResourceID) AS total FROM SupplyOrder WHERE SupplierID = 2"
        )
        self.assertEqual(suppliers["total"], 2)
        self.assertEqual(resources["total"], 2)

    def test_evidence_queries_run(self):
        script = (config.PROJECT_ROOT / "sql" / "04_queries.sql").read_text(encoding="utf-8")
        statements = list(db.split_sql(script))
        self.assertEqual(len(statements), 5)
        for statement in statements:
            self.assertTrue(db.fetch_all(statement), statement[:60])


class VersioningTests(DatabaseTestCase):
    """Recursive relationship, self-join and recursive CTE on TechnicalRecord."""

    def test_self_join_pairs_each_version_with_the_previous_one(self):
        rows = services.compare_with_previous(1)
        self.assertEqual([row["VersionNumber"] for row in rows], [1, 2, 3])
        self.assertEqual([row["PreviousVersion"] for row in rows], [None, 1, 2])
        self.assertIn("0.05", rows[1]["PreviousSpecification"])
        self.assertIn("0.03", rows[1]["CurrentSpecification"])

    def test_recursive_cte_returns_the_whole_chain(self):
        rows = services.version_history(3)
        self.assertEqual([row["VersionNumber"] for row in rows], [1, 2, 3])
        self.assertEqual([row["StepsBack"] for row in rows], [2, 1, 0])
        self.assertEqual([row["ParentRecordID"] for row in rows], [None, 1, 2])

    def test_recursive_cte_from_an_older_version_stops_there(self):
        rows = services.version_history(2)
        self.assertEqual([row["VersionNumber"] for row in rows], [1, 2])

    def test_amend_adds_a_version_and_keeps_the_old_one(self):
        before = db.fetch_one("SELECT SpecificationData FROM TechnicalRecord WHERE RecordID = 5")
        new_id = services.amend_record(self.user(3), 5, "Torque 38 Nm.", "Field feedback.")
        new = db.fetch_one("SELECT * FROM TechnicalRecord WHERE RecordID = %s", (new_id,))
        self.assertEqual(new["VersionNumber"], 3)
        self.assertEqual(new["ParentRecordID"], 5)
        self.assertEqual(new["ResourceID"], 2)
        after = db.fetch_one("SELECT SpecificationData FROM TechnicalRecord WHERE RecordID = 5")
        self.assertEqual(before, after)
        self.assertEqual(len(services.version_history(new_id)), 3)
        with self.assertRaises(ServiceError):  # record 5 is no longer the latest
            services.amend_record(self.user(3), 5, "Torque 40 Nm.", "Too late.")

    def test_first_version_only_once_per_resource(self):
        new_id = services.create_first_version(self.user(1), 4, "Hardness 75 Shore A.")
        row = db.fetch_one("SELECT * FROM TechnicalRecord WHERE RecordID = %s", (new_id,))
        self.assertEqual(row["VersionNumber"], 1)
        self.assertIsNone(row["ParentRecordID"])
        with self.assertRaises(ServiceError):
            services.create_first_version(self.user(1), 4, "Second first version.")

    def test_amend_needs_a_reason(self):
        with self.assertRaises(ServiceError):
            services.amend_record(self.user(1), 6, "New spec", "   ")

    def test_records_cannot_be_updated_or_deleted(self):
        self.assert_sql_error(
            SIGNAL, "UPDATE TechnicalRecord SET SpecificationData = 'x' WHERE RecordID = 1"
        )
        self.assert_sql_error(SIGNAL, "DELETE FROM TechnicalRecord WHERE RecordID = 1")

    def test_broken_version_chains_are_rejected(self):
        insert = (
            "INSERT INTO TechnicalRecord (ResourceID, ParentRecordID, VersionNumber, "
            "SpecificationData, CreatedByID) VALUES (%s, %s, %s, 'x', 1)"
        )
        self.assert_sql_error(SIGNAL, insert, (3, None, 2))  # no parent but not version 1
        self.assert_sql_error(SIGNAL, insert, (3, 6, 5))  # skips version numbers
        self.assert_sql_error(SIGNAL, insert, (3, 3, 4))  # parent belongs to resource 1
        # Version 2 of resource 1 already has a child, so no second branch.
        self.assert_sql_error(DUPLICATE, insert, (1, 2, 3))


class BusinessRuleTests(DatabaseTestCase):
    def test_chemical_composition_is_locked(self):
        self.assert_sql_error(
            SIGNAL, "UPDATE SupplyResources SET ChemicalComposition = 'Fe' WHERE ResourceID = 1"
        )
        db.execute("UPDATE SupplyResources SET ResourceName = ResourceName WHERE ResourceID = 1")

    def test_only_engineers_inspect(self):
        self.assert_sql_error(
            SIGNAL,
            "INSERT INTO InitialReport (EquipmentID, InspectorID, InspectionDate, "
            "FindingsSummary, ApprovalStatus) VALUES (6, 4, '2026-06-01', 'x', 'Pending')",
        )
        self.assert_sql_error(
            SIGNAL, "UPDATE InitialReport SET InspectorID = 5 WHERE InitialReportID = 1"
        )

    def test_only_engineers_do_maintenance(self):
        self.assert_sql_error(
            SIGNAL,
            "INSERT INTO MaintenanceRecord (EquipmentID, EmployeeID, MaintenanceDate, "
            "MaintenanceType, ProblemFound, WorkDescription, HealthAfter) "
            "VALUES (1, 5, '2026-06-01 10:00:00', 'Repair', 'x', 'x', 'Good')",
        )
        self.assert_sql_error(
            SIGNAL, "UPDATE MaintenanceRecord SET EmployeeID = 4 WHERE MaintenanceID = 1"
        )

    def test_status_values_are_checked(self):
        self.assert_sql_error(
            3819, "UPDATE Equipment SET DamagesStatus = 'Exploded' WHERE EquipmentID = 1"
        )
        self.assert_sql_error(3819, "UPDATE SupplyOrder SET Quantity = 0 WHERE OrderID = 1")

    def test_quality_records_cannot_be_deleted(self):
        self.assert_sql_error(SIGNAL, "DELETE FROM InitialReport WHERE InitialReportID = 1")
        self.assert_sql_error(SIGNAL, "DELETE FROM MaintenanceRecord WHERE MaintenanceID = 1")

    def test_used_rows_cannot_be_deleted(self):
        self.assert_sql_error(1451, "DELETE FROM Supplier WHERE SupplierID = 1")


class MaintenanceHealthTests(DatabaseTestCase):
    """Current health is derived from the latest maintenance job."""

    INSERT = (
        "INSERT INTO MaintenanceRecord (EquipmentID, EmployeeID, MaintenanceDate, "
        "MaintenanceType, PartServiced, ProblemFound, WorkDescription, HealthAfter) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
    )

    def test_a_job_records_problem_solution_part_and_health(self):
        row = db.fetch_one("SELECT * FROM MaintenanceRecord WHERE MaintenanceID = 4")
        self.assertEqual(row["MaintenanceType"], "Replacement")
        self.assertEqual(row["PartServiced"], "Rod wiper seal")
        self.assertIn("wiper seal had hardened", row["ProblemFound"])
        self.assertIn("Replaced the rod wiper seal", row["WorkDescription"])
        self.assertEqual(row["HealthAfter"], "Fair")

    def test_current_health_comes_from_the_latest_job(self):
        health = services.equipment_health_by_id()
        self.assertEqual(len(health), 6)  # every equipment is listed
        # Equipment 5: Fair in May, Good in June -> Good now.
        self.assertEqual(health[5]["CurrentHealth"], "Good")
        self.assertEqual(health[5]["JobCount"], 2)
        self.assertEqual(health[5]["LastPartServiced"], "Rod straightness")
        self.assertEqual(health[3]["CurrentHealth"], "Out of Service")
        self.assertEqual(health[2]["CurrentHealth"], "Fair")
        # Equipment 6 has never been serviced.
        self.assertEqual(health[6]["CurrentHealth"], "Not serviced yet")
        self.assertEqual(health[6]["JobCount"], 0)
        self.assertIsNone(health[6]["LastMaintenance"])

    def test_a_new_job_changes_the_current_health(self):
        self.assertEqual(services.equipment_health_by_id()[4]["CurrentHealth"], "Not serviced yet")
        db.execute(self.INSERT, (4, 1, "2026-07-01 08:00:00", "Inspection", "Thread",
                                 "Thread galling on 2 of 20 sampled bolts.",
                                 "Scrapped the two bolts and lubricated the rest.", "Poor"))
        self.assertEqual(services.equipment_health_by_id()[4]["CurrentHealth"], "Poor")
        db.execute(self.INSERT, (4, 2, "2026-07-09 08:00:00", "Repair", None,
                                 "Re-sample after lubrication.", "No galling in 20 samples.", "Good"))
        after = services.equipment_health_by_id()[4]
        self.assertEqual((after["CurrentHealth"], after["JobCount"]), ("Good", 2))
        # An older job entered late does not override the newer result.
        db.execute(self.INSERT, (4, 3, "2026-06-01 08:00:00", "Inspection", None,
                                 "Incoming check.", "Logged late.", "Fair"))
        self.assertEqual(services.equipment_health_by_id()[4]["CurrentHealth"], "Good")

    def test_health_and_type_values_are_checked(self):
        values = [1, 1, "2026-08-01 08:00:00", "Repair", None, "p", "w", "Good"]
        for index, bad in ((3, "Magic"), (7, "Excellent")):
            params = list(values)
            params[index] = bad
            self.assert_sql_error(3819, self.INSERT, params)
        for index in (5, 6, 7):  # problem, work done and health are all required
            params = list(values)
            params[index] = None
            self.assert_sql_error(1048, self.INSERT, params)


class AuditExportTests(DatabaseTestCase):
    def test_export_writes_a_file_and_logs_its_hash(self):
        path = EXPORT_DIR / "test_export.json"
        export_id = services.create_audit_export(self.user(1), 3, 6, path)
        self.assertTrue(path.exists())
        text = path.read_text(encoding="utf-8")
        for expected in ("Titanium Blade Blank", "Ti 89.5%", "+/-0.05 mm", "+/-0.02 mm",
                         "crack initiation at 410,000 cycles", "moved it to quarantine",
                         "Out of Service"):
            self.assertIn(expected, text)

        row = db.fetch_one("SELECT * FROM ExternalAuditExport WHERE ExportID = %s", (export_id,))
        self.assertEqual(row["ClearanceStatus"], "Shared")
        self.assertIsNone(row["ClearDate"])
        self.assertEqual(row["FileHash"], security.sha256_of_file(path))
        self.assertEqual(services.verify_export_file(export_id, path)[0], True)

        path.write_text(text.replace("0.02", "0.20"), encoding="utf-8")  # tamper with it
        self.assertEqual(services.verify_export_file(export_id, path)[0], False)

    def test_failed_export_leaves_no_file_behind(self):
        path = EXPORT_DIR / "should_not_exist.json"
        with self.assertRaises(Error) as caught:  # employee 2 is not an external auditor
            services.create_audit_export(self.user(1), 3, 2, path)
        self.assertEqual(caught.exception.errno, SIGNAL)
        self.assertFalse(path.exists())

    def test_exporter_must_be_internal(self):
        self.assert_sql_error(
            SIGNAL,
            "INSERT INTO ExternalAuditExport (RecordID, AuditorID, ExportedByID, FileHash) "
            "VALUES (1, 6, 7, REPEAT('a', 64))",
        )

    def test_export_log_cannot_be_rewritten(self):
        self.assert_sql_error(
            SIGNAL, "UPDATE ExternalAuditExport SET FileHash = REPEAT('0', 64) WHERE ExportID = 1"
        )
        self.assert_sql_error(
            SIGNAL, "UPDATE ExternalAuditExport SET AuditorID = 7 WHERE ExportID = 1"
        )

    def test_clearance_flow(self):
        path = EXPORT_DIR / "clearance_export.json"
        export_id = services.create_audit_export(self.user(2), 1, 7, path)
        manager = self.user(5)
        with self.assertRaises(ServiceError):  # a date is required
            services.set_clearance(manager, export_id, "Cleared", None)
        with self.assertRaises(ServiceError):  # engineers cannot close an audit
            services.set_clearance(self.user(1), export_id, "Cleared", date.today())

        services.set_clearance(manager, export_id, "Cleared", date(2026, 12, 1))
        row = db.fetch_one("SELECT * FROM ExternalAuditExport WHERE ExportID = %s", (export_id,))
        self.assertEqual((row["ClearanceStatus"], row["ClearDate"]), ("Cleared", date(2026, 12, 1)))

        services.set_clearance(manager, export_id, "Leaked", date(2026, 12, 2))
        row = db.fetch_one("SELECT * FROM ExternalAuditExport WHERE ExportID = %s", (export_id,))
        self.assertEqual((row["ClearanceStatus"], row["ClearDate"]), ("Leaked", None))

        self.assert_sql_error(
            3819,
            "UPDATE ExternalAuditExport SET ClearanceStatus = 'Cleared', ClearDate = NULL "
            "WHERE ExportID = %s",
            (export_id,),
        )

    def test_auditor_sees_only_own_exports(self):
        nadia = services.list_exports(self.user(6))
        self.assertTrue(nadia)
        self.assertTrue(all(row["AuditorID"] == 6 for row in nadia))
        everyone = services.list_exports(self.user(5))
        self.assertGreater(len(everyone), len(nadia))
        with self.assertRaises(ServiceError):  # the scrum master has no access at all
            services.list_exports(self.user(4))


class PermissionTests(unittest.TestCase):
    def test_role_matrix(self):
        can = permissions.can
        self.assertTrue(can("Engineer", "MaintenanceRecord", "create"))
        self.assertTrue(can("Engineer", "TechnicalRecord", "create"))
        self.assertFalse(can("Engineer", "TechnicalRecord", "update"))
        self.assertFalse(can("Engineer", "TechnicalRecord", "delete"))
        self.assertFalse(can("Engineer", "SupplyOrder", "create"))
        self.assertTrue(can("Scrum Master", "SupplyOrder", "create"))
        self.assertFalse(can("Scrum Master", "MaintenanceRecord", "read"))
        self.assertTrue(can("Project Manager", "ExternalAuditExport", "update"))
        self.assertFalse(can("Project Manager", "ExternalAuditExport", "create"))
        self.assertEqual(
            permissions.PERMISSIONS["External Auditor"], {"ExternalAuditExport": permissions.READ}
        )
        self.assertFalse(can("Unknown Role", "Project", "read"))

    def test_nobody_can_change_employees_or_rewrite_history(self):
        for role in permissions.PERMISSIONS:
            for action in ("create", "update", "delete"):
                self.assertFalse(permissions.can(role, "Employee", action))
            for action in ("update", "delete"):
                self.assertFalse(permissions.can(role, "TechnicalRecord", action))
            self.assertFalse(permissions.can(role, "InitialReport", "delete"))
            self.assertFalse(permissions.can(role, "MaintenanceRecord", "delete"))

    def test_every_table_in_the_matrix_exists(self):
        known = set(TABLES) | {"TechnicalRecord", "ExternalAuditExport"}
        for tables in permissions.PERMISSIONS.values():
            self.assertLessEqual(set(tables), known)


class FormParsingTests(unittest.TestCase):
    def test_parse_values(self):
        self.assertEqual(Column("a", "A", kind="int").parse(" 42 "), 42)
        self.assertEqual(Column("a", "A", kind="decimal").parse("12.50"), Decimal("12.50"))
        self.assertEqual(Column("a", "A", kind="date").parse("2026-11-12"), date(2026, 11, 12))
        self.assertEqual(
            Column("a", "A", kind="datetime").parse("2026-11-12 14:30"),
            datetime(2026, 11, 12, 14, 30),
        )
        self.assertIsNone(Column("a", "A", required=False).parse("   "))

    def test_parse_rejects_bad_input(self):
        bad = [
            (Column("a", "A"), ""),
            (Column("a", "A", kind="int"), "4.5"),
            (Column("a", "A", kind="decimal"), "abc"),
            (Column("a", "A", kind="decimal"), "NaN"),
            (Column("a", "A", kind="date"), "12/11/2026"),
            (Column("a", "A", kind="date"), "2026-02-30"),
            (Column("a", "A", kind="datetime"), "2026-11-12"),
            (Column("a", "A", max_length=3), "abcd"),
        ]
        for column, raw in bad:
            with self.assertRaises(ValueError, msg=repr(raw)):
                column.parse(raw)


if __name__ == "__main__":
    unittest.main()
