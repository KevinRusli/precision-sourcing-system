"""Description of the tables the GUI edits with its generic forms.

Each Column says how a field is shown and validated, so one form class
and one list class can serve every simple table.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Optional, Tuple

DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M"


@dataclass(frozen=True)
class Column:
    name: str
    label: str
    kind: str = "text"  # text | long | int | decimal | date | datetime | choice | fk
    required: bool = True
    choices: Tuple[str, ...] = ()
    lookup: Optional[str] = None  # key in LOOKUPS, for kind == "fk"
    editable: bool = True  # False = can be set on create only
    default: Optional[str] = None  # "today", "now", "current_user" or a literal
    max_length: Optional[int] = None

    def parse(self, raw: str) -> Any:
        """Validate text typed by the user and convert it for MySQL."""
        text = raw.strip()
        if text == "":
            if self.required:
                raise ValueError(f"{self.label} is required.")
            return None
        if self.max_length and len(text) > self.max_length:
            raise ValueError(f"{self.label} must be at most {self.max_length} characters.")
        if self.kind == "int":
            try:
                return int(text)
            except ValueError:
                raise ValueError(f"{self.label} must be a whole number.") from None
        if self.kind == "decimal":
            try:
                value = Decimal(text)
            except InvalidOperation:
                raise ValueError(f"{self.label} must be a number.") from None
            if not value.is_finite():
                raise ValueError(f"{self.label} must be a number.")
            return value
        if self.kind == "date":
            try:
                return datetime.strptime(text, DATE_FORMAT).date()
            except ValueError:
                raise ValueError(f"{self.label} must be a date like 2026-11-12.") from None
        if self.kind == "datetime":
            for pattern in (DATETIME_FORMAT, "%Y-%m-%d %H:%M:%S"):
                try:
                    return datetime.strptime(text, pattern)
                except ValueError:
                    continue
            raise ValueError(f"{self.label} must look like 2026-11-12 14:30.")
        return text


@dataclass(frozen=True)
class Table:
    name: str
    title: str
    pk: str
    columns: Tuple[Column, ...]
    singular: str = "record"


def format_value(value: Any) -> str:
    """Text shown in lists and forms for a value read from MySQL."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime(DATETIME_FORMAT)
    if isinstance(value, date):
        return value.strftime(DATE_FORMAT)
    if isinstance(value, Decimal):
        return f"{value.normalize():f}"
    return str(value)


# Queries that turn a foreign key into a readable label (id, label).
LOOKUPS: Dict[str, str] = {
    "project": "SELECT ProjectID AS id, ProjectName AS label FROM Project ORDER BY ProjectName",
    "supplier": "SELECT SupplierID AS id, CompanyName AS label FROM Supplier ORDER BY CompanyName",
    "resource": (
        "SELECT ResourceID AS id, ResourceName AS label FROM SupplyResources ORDER BY ResourceName"
    ),
    "order": (
        "SELECT o.OrderID AS id, "
        "       CONCAT('#', o.OrderID, '  ', r.ResourceName, '  from  ', s.CompanyName) AS label "
        "  FROM SupplyOrder o "
        "  JOIN SupplyResources r ON r.ResourceID = o.ResourceID "
        "  JOIN Supplier s ON s.SupplierID = o.SupplierID "
        " ORDER BY o.OrderID"
    ),
    "equipment": (
        "SELECT EquipmentID AS id, EquipmentName AS label FROM Equipment ORDER BY EquipmentName"
    ),
    "engineer": (
        "SELECT EmployeeID AS id, FullName AS label FROM Employee "
        " WHERE Role = 'Engineer' ORDER BY FullName"
    ),
    "auditor": (
        "SELECT EmployeeID AS id, FullName AS label FROM Employee "
        " WHERE Role = 'External Auditor' ORDER BY FullName"
    ),
    "record": (
        "SELECT t.RecordID AS id, CONCAT(r.ResourceName, '  v', t.VersionNumber) AS label "
        "  FROM TechnicalRecord t "
        "  JOIN SupplyResources r ON r.ResourceID = t.ResourceID "
        " ORDER BY r.ResourceName, t.VersionNumber"
    ),
}

DAMAGE_STATUSES = ("No Damage", "Minor", "Major", "Faulty")
APPROVAL_STATUSES = ("Pending", "Approved", "Rejected")
CLEARANCE_STATUSES = ("Shared", "Returned", "Cleared", "Leaked")
MAINTENANCE_TYPES = ("Inspection", "Repair", "Replacement", "Calibration")
HEALTH_STATUSES = ("Good", "Fair", "Poor", "Out of Service")
NOT_SERVICED = "Not serviced yet"  # shown for equipment without any maintenance

TABLES: Dict[str, Table] = {
    "Project": Table(
        name="Project",
        title="Projects",
        singular="project",
        pk="ProjectID",
        columns=(
            Column("ProjectName", "Project name", max_length=150),
            Column("StartDate", "Start date", kind="date", default="today"),
        ),
    ),
    "SupplyResources": Table(
        name="SupplyResources",
        title="Resources",
        singular="resource",
        pk="ResourceID",
        columns=(
            Column("ProjectID", "Project", kind="fk", lookup="project"),
            Column("ResourceName", "Resource name", max_length=150),
            # Locked after creation (also enforced by a trigger).
            Column("ChemicalComposition", "Chemical composition", kind="long", editable=False),
        ),
    ),
    "Supplier": Table(
        name="Supplier",
        title="Suppliers",
        singular="supplier",
        pk="SupplierID",
        columns=(
            Column("CompanyName", "Company name", max_length=150),
            Column("ContactInfo", "Contact info", max_length=255),
        ),
    ),
    "SupplyOrder": Table(
        name="SupplyOrder",
        title="Orders",
        singular="order",
        pk="OrderID",
        columns=(
            Column("ResourceID", "Resource", kind="fk", lookup="resource"),
            Column("SupplierID", "Supplier", kind="fk", lookup="supplier"),
            Column("Quantity", "Quantity", kind="decimal"),
            Column("OrderDate", "Order date", kind="date", default="today"),
        ),
    ),
    "Equipment": Table(
        name="Equipment",
        title="Equipment",
        singular="equipment",
        pk="EquipmentID",
        columns=(
            Column("OrderID", "Supply order", kind="fk", lookup="order"),
            Column("EquipmentType", "Type", max_length=100),
            Column("EquipmentName", "Name", max_length=150),
            Column(
                "DamagesStatus", "Damage status", kind="choice",
                choices=DAMAGE_STATUSES, default="No Damage",
            ),
            Column("PictureURL", "Picture URL", required=False, max_length=500),
        ),
    ),
    "InitialReport": Table(
        name="InitialReport",
        title="Initial Reports",
        singular="initial report",
        pk="InitialReportID",
        columns=(
            Column("EquipmentID", "Equipment", kind="fk", lookup="equipment"),
            Column(
                "InspectorID", "Inspector", kind="fk", lookup="engineer",
                default="current_user",
            ),
            Column("InspectionDate", "Inspection date", kind="date", default="today"),
            Column("LaserScanURL", "Laser scan URL", required=False, max_length=500),
            Column("DimensionData", "Dimension data", required=False, max_length=255),
            Column("TestData", "Stress-test data", kind="long", required=False),
            Column("QCNotes", "QC notes", kind="long", required=False),
            Column("FindingsSummary", "Findings summary", kind="long"),
            Column(
                "ApprovalStatus", "Approval status", kind="choice",
                choices=APPROVAL_STATUSES, default="Pending",
            ),
        ),
    ),
    "MaintenanceRecord": Table(
        name="MaintenanceRecord",
        title="Maintenance",
        singular="maintenance record",
        pk="MaintenanceID",
        columns=(
            Column("EquipmentID", "Equipment", kind="fk", lookup="equipment"),
            Column(
                "EmployeeID", "Assigned engineer", kind="fk", lookup="engineer",
                default="current_user",
            ),
            Column("MaintenanceDate", "Maintenance date", kind="datetime", default="now"),
            Column(
                "MaintenanceType", "Type of work", kind="choice",
                choices=MAINTENANCE_TYPES, default="Repair",
            ),
            Column("PartServiced", "Part changed or fixed", required=False, max_length=150),
            Column("ProblemFound", "Problem found", kind="long"),
            Column("WorkDescription", "Work done to solve it", kind="long"),
            Column("HealthAfter", "Health after the work", kind="choice", choices=HEALTH_STATUSES),
        ),
    ),
    # PasswordHash is deliberately not listed: the GUI never shows it.
    "Employee": Table(
        name="Employee",
        title="Employees",
        singular="employee",
        pk="EmployeeID",
        columns=(
            Column("FullName", "Full name", max_length=100),
            Column("Role", "Role"),
        ),
    ),
}
