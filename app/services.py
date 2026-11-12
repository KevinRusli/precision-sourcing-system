"""Business logic: login, technical record versioning and audit exports.

The recursive relationship (TechnicalRecord.ParentRecordID), the self-join
and the recursive CTE are all used here by real features of the app.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from . import db, permissions, security


class ServiceError(Exception):
    """A problem the user can fix. The message is shown as-is."""


# ---------------------------------------------------------------------
# Login and authorisation
# ---------------------------------------------------------------------
def authenticate(full_name: str, password: str) -> Optional[Dict[str, Any]]:
    """Return the employee (without the hash) when name and password match."""
    row = db.fetch_one(
        "SELECT EmployeeID, FullName, Role, PasswordHash FROM Employee WHERE FullName = %s",
        (full_name.strip(),),
    )
    if row is None or not security.verify_password(password, row["PasswordHash"]):
        return None
    return {"EmployeeID": row["EmployeeID"], "FullName": row["FullName"], "Role": row["Role"]}


def get_employee(employee_id: int) -> Dict[str, Any]:
    """Look up an employee by id (never returns the password hash)."""
    row = db.fetch_one(
        "SELECT EmployeeID, FullName, Role FROM Employee WHERE EmployeeID = %s", (employee_id,)
    )
    if row is None:
        raise ServiceError(f"Employee {employee_id} does not exist.")
    return row


def authorize(user: Dict[str, Any], table: str, action: str) -> None:
    """Stop the operation when the user's role does not allow it."""
    if not permissions.can(user["Role"], table, action):
        raise ServiceError(f"Your role ({user['Role']}) is not allowed to {action} here.")


# ---------------------------------------------------------------------
# Technical records (versioned, append-only)
# ---------------------------------------------------------------------
RECORD_LIST_SQL = """
SELECT t.RecordID,
       t.ResourceID,
       r.ResourceName,
       t.VersionNumber,
       t.SpecificationData,
       t.ChangeReason,
       t.CreatedAt,
       e.FullName AS CreatedBy,
       t.ParentRecordID,
       NOT EXISTS (
           SELECT 1 FROM TechnicalRecord AS child
            WHERE child.ParentRecordID = t.RecordID
       ) AS IsLatest
  FROM TechnicalRecord AS t
  JOIN SupplyResources AS r ON r.ResourceID = t.ResourceID
  JOIN Employee AS e ON e.EmployeeID = t.CreatedByID
 ORDER BY r.ResourceName, t.VersionNumber
"""

# Self-join: every version of a resource next to the version it replaced.
COMPARE_SQL = """
SELECT cur.RecordID,
       cur.VersionNumber,
       cur.SpecificationData  AS CurrentSpecification,
       cur.ChangeReason,
       prev.VersionNumber     AS PreviousVersion,
       prev.SpecificationData AS PreviousSpecification
  FROM TechnicalRecord AS cur
  LEFT JOIN TechnicalRecord AS prev
         ON cur.ParentRecordID = prev.RecordID
 WHERE cur.ResourceID = %s
 ORDER BY cur.VersionNumber
"""

# Recursive CTE: start at one version and follow ParentRecordID back to
# version 1, however many versions there are.
HISTORY_SQL = """
WITH RECURSIVE VersionHistory AS (
    SELECT t.RecordID, t.ParentRecordID, t.VersionNumber, t.SpecificationData,
           t.ChangeReason, t.CreatedAt, t.CreatedByID, 0 AS StepsBack
      FROM TechnicalRecord AS t
     WHERE t.RecordID = %s

    UNION ALL

    SELECT p.RecordID, p.ParentRecordID, p.VersionNumber, p.SpecificationData,
           p.ChangeReason, p.CreatedAt, p.CreatedByID, h.StepsBack + 1
      FROM TechnicalRecord AS p
      JOIN VersionHistory AS h ON h.ParentRecordID = p.RecordID
)
SELECT h.RecordID,
       h.VersionNumber,
       h.SpecificationData,
       h.ChangeReason,
       h.CreatedAt,
       e.FullName AS CreatedBy,
       h.ParentRecordID,
       h.StepsBack
  FROM VersionHistory AS h
  JOIN Employee AS e ON e.EmployeeID = h.CreatedByID
 ORDER BY h.VersionNumber
"""


def list_records() -> List[Dict[str, Any]]:
    return db.fetch_all(RECORD_LIST_SQL)


def compare_with_previous(resource_id: int) -> List[Dict[str, Any]]:
    """Self-join result for one resource."""
    return db.fetch_all(COMPARE_SQL, (resource_id,))


def version_history(record_id: int) -> List[Dict[str, Any]]:
    """Recursive CTE result: the record and all of its ancestors."""
    return db.fetch_all(HISTORY_SQL, (record_id,))


def create_first_version(user: Dict[str, Any], resource_id: int, specification: str) -> int:
    """Create version 1 of a resource's technical record."""
    authorize(user, "TechnicalRecord", "create")
    specification = _required_text(specification, "Specification")
    with db.transaction() as cursor:
        cursor.execute(
            "SELECT RecordID FROM TechnicalRecord WHERE ResourceID = %s LIMIT 1", (resource_id,)
        )
        if cursor.fetchone():
            raise ServiceError(
                "This resource already has a technical record. "
                "Select its latest version and choose Amend."
            )
        cursor.execute(
            "INSERT INTO TechnicalRecord "
            "    (ResourceID, ParentRecordID, VersionNumber, SpecificationData, "
            "     CreatedAt, CreatedByID) "
            "VALUES (%s, NULL, 1, %s, %s, %s)",
            (resource_id, specification, _now(), user["EmployeeID"]),
        )
        return cursor.lastrowid


def amend_record(
    user: Dict[str, Any], record_id: int, specification: str, change_reason: str
) -> int:
    """Non-destructive amendment: insert a new version whose parent is the
    current latest version. The old version is never touched."""
    authorize(user, "TechnicalRecord", "create")
    specification = _required_text(specification, "Specification")
    change_reason = _required_text(change_reason, "Change reason")
    with db.transaction() as cursor:
        cursor.execute(
            "SELECT RecordID, ResourceID, VersionNumber FROM TechnicalRecord "
            " WHERE RecordID = %s FOR UPDATE",
            (record_id,),
        )
        parent = cursor.fetchone()
        if parent is None:
            raise ServiceError("That technical record no longer exists.")
        cursor.execute(
            "SELECT RecordID FROM TechnicalRecord WHERE ParentRecordID = %s", (record_id,)
        )
        if cursor.fetchone():
            raise ServiceError(
                "Only the latest version can be amended. Select the latest version first."
            )
        cursor.execute(
            "INSERT INTO TechnicalRecord "
            "    (ResourceID, ParentRecordID, VersionNumber, SpecificationData, "
            "     ChangeReason, CreatedAt, CreatedByID) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                parent["ResourceID"],
                parent["RecordID"],
                parent["VersionNumber"] + 1,
                specification,
                change_reason,
                _now(),
                user["EmployeeID"],
            ),
        )
        return cursor.lastrowid


def _now() -> datetime:
    """Current time of this computer, so every timestamp uses the same clock."""
    return datetime.now().replace(microsecond=0)


def _required_text(value: str, label: str) -> str:
    text = (value or "").strip()
    if not text:
        raise ServiceError(f"{label} is required.")
    return text


# ---------------------------------------------------------------------
# External audit exports
# ---------------------------------------------------------------------
EXPORT_LIST_SQL = """
SELECT x.ExportID,
       x.RecordID,
       CONCAT(r.ResourceName, '  v', t.VersionNumber) AS RecordLabel,
       x.AuditorID,
       auditor.FullName  AS AuditorName,
       exporter.FullName AS ExportedBy,
       x.ExportDate,
       x.ClearDate,
       x.ClearanceStatus,
       x.FileHash
  FROM ExternalAuditExport AS x
  JOIN TechnicalRecord AS t ON t.RecordID = x.RecordID
  JOIN SupplyResources AS r ON r.ResourceID = t.ResourceID
  JOIN Employee AS auditor  ON auditor.EmployeeID = x.AuditorID
  JOIN Employee AS exporter ON exporter.EmployeeID = x.ExportedByID
"""


def list_exports(user: Dict[str, Any]) -> List[Dict[str, Any]]:
    """All exports, or only the user's own when the user is an external auditor."""
    authorize(user, "ExternalAuditExport", "read")
    if user["Role"] == permissions.EXTERNAL_AUDITOR:
        return db.fetch_all(
            EXPORT_LIST_SQL + " WHERE x.AuditorID = %s ORDER BY x.ExportID",
            (user["EmployeeID"],),
        )
    return db.fetch_all(EXPORT_LIST_SQL + " ORDER BY x.ExportID")


def build_export_payload(record_id: int, auditor_id: int, exporter_id: int) -> Dict[str, Any]:
    """Collect the technical history that is handed to the auditor."""
    resource = db.fetch_one(
        "SELECT r.ResourceID, r.ResourceName, r.ChemicalComposition, p.ProjectName "
        "  FROM TechnicalRecord t "
        "  JOIN SupplyResources r ON r.ResourceID = t.ResourceID "
        "  JOIN Project p ON p.ProjectID = r.ProjectID "
        " WHERE t.RecordID = %s",
        (record_id,),
    )
    if resource is None:
        raise ServiceError("That technical record no longer exists.")
    people = {
        row["EmployeeID"]: row
        for row in db.fetch_all(
            "SELECT EmployeeID, FullName, Role FROM Employee WHERE EmployeeID IN (%s, %s)",
            (auditor_id, exporter_id),
        )
    }
    if auditor_id not in people or exporter_id not in people:
        raise ServiceError("The selected auditor or exporter does not exist.")
    inspections = db.fetch_all(
        "SELECT q.EquipmentName, s.CompanyName AS Supplier, i.InspectionDate, "
        "       e.FullName AS Inspector, i.DimensionData, i.TestData, i.QCNotes, "
        "       i.LaserScanURL, i.FindingsSummary, i.ApprovalStatus "
        "  FROM InitialReport i "
        "  JOIN Equipment q ON q.EquipmentID = i.EquipmentID "
        "  JOIN SupplyOrder o ON o.OrderID = q.OrderID "
        "  JOIN Supplier s ON s.SupplierID = o.SupplierID "
        "  JOIN Employee e ON e.EmployeeID = i.InspectorID "
        " WHERE o.ResourceID = %s "
        " ORDER BY i.InspectionDate, q.EquipmentName",
        (resource["ResourceID"],),
    )
    maintenance = db.fetch_all(
        "SELECT q.EquipmentName, m.MaintenanceDate, e.FullName AS Engineer, "
        "       m.MaintenanceType, m.PartServiced, m.ProblemFound, m.WorkDescription, "
        "       m.HealthAfter "
        "  FROM MaintenanceRecord m "
        "  JOIN Equipment q ON q.EquipmentID = m.EquipmentID "
        "  JOIN SupplyOrder o ON o.OrderID = q.OrderID "
        "  JOIN Employee e ON e.EmployeeID = m.EmployeeID "
        " WHERE o.ResourceID = %s "
        " ORDER BY m.MaintenanceDate, m.MaintenanceID",
        (resource["ResourceID"],),
    )
    return {
        "export": {
            "record_id": record_id,
            "auditor": people[auditor_id]["FullName"],
            "exported_by": people[exporter_id]["FullName"],
            "exported_at": _now(),
        },
        "resource": resource,
        "version_history": version_history(record_id),
        "initial_inspections": inspections,
        "maintenance_history": maintenance,
    }


def create_audit_export(
    user: Dict[str, Any], record_id: int, auditor_id: int, file_path: Union[str, Path]
) -> int:
    """Write the technical history to a file, hash it and log the export."""
    authorize(user, "ExternalAuditExport", "create")
    payload = build_export_payload(record_id, auditor_id, user["EmployeeID"])
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    try:
        return db.execute(
            "INSERT INTO ExternalAuditExport "
            "    (RecordID, AuditorID, ExportedByID, ExportDate, ClearanceStatus, FileHash) "
            "VALUES (%s, %s, %s, %s, 'Shared', %s)",
            (
                record_id,
                auditor_id,
                user["EmployeeID"],
                payload["export"]["exported_at"],
                security.sha256_of_file(path),
            ),
        )
    except Exception:
        # Never leave a proprietary file on disk that the log does not know about.
        path.unlink(missing_ok=True)
        raise


def verify_export_file(export_id: int, file_path: Union[str, Path]) -> Tuple[bool, str, str]:
    """Compare a file with the hash stored at export time.

    Returns (matches, stored_hash, actual_hash).
    """
    row = db.fetch_one(
        "SELECT FileHash FROM ExternalAuditExport WHERE ExportID = %s", (export_id,)
    )
    if row is None:
        raise ServiceError("That export no longer exists.")
    actual = security.sha256_of_file(file_path)
    return actual == row["FileHash"], row["FileHash"], actual


def set_clearance(
    user: Dict[str, Any], export_id: int, status: str, clear_date: Optional[date]
) -> None:
    """Record that an exported file was returned, cleared or leaked."""
    authorize(user, "ExternalAuditExport", "update")
    if status in ("Returned", "Cleared") and clear_date is None:
        raise ServiceError("A clear date is required when the status is Returned or Cleared.")
    if status not in ("Returned", "Cleared"):
        clear_date = None  # nothing has been cleared yet
    db.execute(
        "UPDATE ExternalAuditExport SET ClearanceStatus = %s, ClearDate = %s WHERE ExportID = %s",
        (status, clear_date, export_id),
    )


# ---------------------------------------------------------------------
# Equipment health (derived from maintenance)
# ---------------------------------------------------------------------
# Non-recursive CTE with a window function: number each machine's jobs from
# newest to oldest, then keep job number 1. The current health is read from
# the latest job, so it is never stored twice.
HEALTH_SQL = """
WITH RankedMaintenance AS (
    SELECT m.EquipmentID, m.MaintenanceDate, m.MaintenanceType, m.PartServiced,
           m.ProblemFound, m.WorkDescription, m.HealthAfter,
           ROW_NUMBER() OVER (
               PARTITION BY m.EquipmentID
               ORDER BY m.MaintenanceDate DESC, m.MaintenanceID DESC
           ) AS JobRank,
           COUNT(*) OVER (PARTITION BY m.EquipmentID) AS JobCount
      FROM MaintenanceRecord AS m
)
SELECT q.EquipmentID,
       q.EquipmentName,
       q.EquipmentType,
       COALESCE(r.HealthAfter, 'Not serviced yet') AS CurrentHealth,
       r.MaintenanceDate AS LastMaintenance,
       r.PartServiced    AS LastPartServiced,
       r.ProblemFound    AS LastProblem,
       r.WorkDescription AS LastWorkDone,
       COALESCE(r.JobCount, 0) AS JobCount
  FROM Equipment AS q
  LEFT JOIN RankedMaintenance AS r
         ON r.EquipmentID = q.EquipmentID
        AND r.JobRank = 1
 ORDER BY q.EquipmentName
"""


def equipment_health() -> List[Dict[str, Any]]:
    """One row per piece of equipment with its current health."""
    return db.fetch_all(HEALTH_SQL)


def equipment_health_by_id() -> Dict[int, Dict[str, Any]]:
    """The same result, keyed by EquipmentID (used by the Equipment tab)."""
    return {row["EquipmentID"]: row for row in equipment_health()}
