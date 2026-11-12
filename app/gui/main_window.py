"""Main screen: one tab per table the signed-in role may see."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict

from .. import APP_NAME, config, services
from ..permissions import can
from ..tables import TABLES
from .audit_tab import AuditExportTab
from .maintenance_tab import MaintenanceTab
from .table_tab import TableTab
from .technical_tab import TechnicalRecordTab

# Order of the tabs, following the flow of the case study.
TAB_ORDER = (
    ("Project", "Projects"),
    ("SupplyResources", "Resources"),
    ("Supplier", "Suppliers"),
    ("SupplyOrder", "Orders"),
    ("Equipment", "Equipment"),
    ("InitialReport", "Initial Reports"),
    ("MaintenanceRecord", "Maintenance"),
    ("TechnicalRecord", "Technical Records"),
    ("ExternalAuditExport", "Audit Exports"),
    ("Employee", "Employees"),
)


class MainFrame(ttk.Frame):
    def __init__(self, parent: tk.Misc, user: Dict[str, Any], on_logout: Callable[[], None]):
        super().__init__(parent)
        self.user = user

        header = ttk.Frame(self, style="Header.TFrame", padding=(18, 12))
        header.pack(fill="x")
        ttk.Label(header, text=APP_NAME, style="Header.TLabel").pack(side="left")
        ttk.Button(header, text="Sign out", style="Header.TButton", command=on_logout).pack(
            side="right"
        )
        ttk.Label(
            header, text=f"{user['FullName']}  |  {user['Role']}", style="HeaderUser.TLabel"
        ).pack(side="right", padx=14)

        settings = config.settings
        ttk.Label(
            self,
            style="Muted.TLabel",
            text=f"MySQL: {settings.database} on {settings.host}:{settings.port} as {settings.user}",
        ).pack(side="bottom", anchor="w", padx=16, pady=(0, 8))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        for table_name, title in TAB_ORDER:
            if not can(user["Role"], table_name, "read"):
                continue
            if table_name == "TechnicalRecord":
                tab: ttk.Frame = TechnicalRecordTab(self.notebook, user)
            elif table_name == "ExternalAuditExport":
                tab = AuditExportTab(self.notebook, user)
            elif table_name == "MaintenanceRecord":
                tab = MaintenanceTab(self.notebook, user)
            elif table_name == "Equipment":
                # Current health is calculated from the latest maintenance job.
                tab = TableTab(
                    self.notebook, TABLES["Equipment"], user,
                    extra_columns=(
                        ("CurrentHealth", "Current health", 130),
                        ("LastMaintenance", "Last maintenance", 140),
                    ),
                    extra_loader=services.equipment_health_by_id,
                    health_key="CurrentHealth",
                )
            else:
                tab = TableTab(self.notebook, TABLES[table_name], user)
            self.notebook.add(tab, text=title)
        # Reload a tab whenever it is opened, so it shows changes made elsewhere.
        self.notebook.bind("<<NotebookTabChanged>>", lambda _event: self.refresh_current())

    def refresh_current(self) -> None:
        current = self.notebook.select()
        if current:
            self.notebook.nametowidget(current).refresh()
