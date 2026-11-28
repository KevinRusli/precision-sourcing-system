"""Role-based access: which role may do what on which table.

This is the only place to edit when the access rules change.
Actions: read, create, update, delete.
"""
from __future__ import annotations

from typing import Dict, FrozenSet

ENGINEER = "Engineer"
SCRUM_MASTER = "Scrum Master"
PROJECT_MANAGER = "Project Manager"
EXTERNAL_AUDITOR = "External Auditor"

READ: FrozenSet[str] = frozenset({"read"})
FULL: FrozenSet[str] = frozenset({"read", "create", "update", "delete"})

PERMISSIONS: Dict[str, Dict[str, FrozenSet[str]]] = {
    # Engineers inspect, maintain, write technical records and send them
    # to external auditors.
    ENGINEER: {
        "Project": READ,
        "SupplyResources": READ,
        "Supplier": READ,
        "SupplyOrder": READ,
        "Equipment": FULL,
        # Quality records can be added and corrected but never deleted.
        "InitialReport": frozenset({"read", "create", "update"}),
        "MaintenanceRecord": frozenset({"read", "create", "update"}),
        # Technical records are append-only: read, or create a new version.
        "TechnicalRecord": frozenset({"read", "create"}),
        "ExternalAuditExport": frozenset({"read", "create"}),
    },
    # The scrum master handles sourcing: suppliers and orders.
    SCRUM_MASTER: {
        "Project": READ,
        "SupplyResources": READ,
        "Supplier": FULL,
        "SupplyOrder": FULL,
        "Equipment": READ,
    },
    # The project manager owns projects and resources, sees everything,
    # and closes audit exports once files are returned or cleared.
    PROJECT_MANAGER: {
        "Project": FULL,
        "SupplyResources": FULL,
        "Supplier": READ,
        "SupplyOrder": READ,
        "Equipment": READ,
        "InitialReport": READ,
        "MaintenanceRecord": READ,
        "TechnicalRecord": READ,
        "ExternalAuditExport": frozenset({"read", "update"}),
        "Employee": READ,
    },
    # External auditors only see the exports that were sent to them.
    EXTERNAL_AUDITOR: {
        "ExternalAuditExport": READ,
    },
}


def can(role: str, table: str, action: str) -> bool:
    """True when the role may perform the action on the table."""
    return action in PERMISSIONS.get(role, {}).get(table, frozenset())
