"""Audit Exports tab: send a technical history to an external auditor,
check a file against its stored hash, and record when it was cleared."""
from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional

from .. import APP_NAME, config, crud, services
from ..permissions import EXTERNAL_AUDITOR, can
from ..tables import CLEARANCE_STATUSES, Column
from .widgets import FormDialog, fill_tree, guarded, make_tree, one_line, selected_id

LIST_COLUMNS = [
    ("id", "ID", 50, "e"),
    ("record", "Technical record", 230, "w"),
    ("auditor", "Auditor", 130, "w"),
    ("by", "Exported by", 110, "w"),
    ("exported", "Export date", 140, "w"),
    ("status", "Status", 90, "w"),
    ("cleared", "Clear date", 110, "w"),
    ("hash", "File hash (SHA-256)", 520, "w"),
]

EXPORT_FORM = (
    Column("RecordID", "Technical record", kind="fk", lookup="record"),
    Column("AuditorID", "External auditor", kind="fk", lookup="auditor"),
)
CLEARANCE_FORM = (
    Column("ClearanceStatus", "Status", kind="choice", choices=CLEARANCE_STATUSES),
    Column("ClearDate", "Clear date", kind="date", required=False, default="today"),
)


class AuditExportTab(ttk.Frame):
    def __init__(self, parent: tk.Misc, user: Dict[str, Any]):
        super().__init__(parent, padding=14)
        self.user = user
        role = user["Role"]
        self.can_create = can(role, "ExternalAuditExport", "create")
        self.can_update = can(role, "ExternalAuditExport", "update")
        self._rows: List[Dict[str, Any]] = []
        self._build()

    def _build(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 10))
        if self.can_create:
            ttk.Button(bar, text="New export", style="Accent.TButton", command=self.on_export).pack(
                side="left", padx=(0, 6)
            )
        ttk.Button(bar, text="Verify file", command=self.on_verify).pack(side="left", padx=(0, 6))
        if self.can_update:
            ttk.Button(bar, text="Update clearance", command=self.on_clearance).pack(
                side="left", padx=(0, 6)
            )
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left")

        if self.user["Role"] == EXTERNAL_AUDITOR:
            note = "You only see the exports that were sent to you."
        else:
            note = (
                "Every export is logged with the SHA-256 of the file. "
                "Verify file checks that a copy was not altered."
            )
        ttk.Label(self, text=note, style="Muted.TLabel").pack(
            side="bottom", anchor="w", pady=(8, 0)
        )

        frame, self.tree = make_tree(self, LIST_COLUMNS)
        frame.pack(fill="both", expand=True)

    # -- data ----------------------------------------------------------------
    @guarded
    def refresh(self) -> None:
        self._rows = services.list_exports(self.user)
        fill_tree(
            self.tree,
            [
                (
                    row["ExportID"],
                    [
                        row["ExportID"],
                        row["RecordLabel"],
                        row["AuditorName"],
                        row["ExportedBy"],
                        one_line(row["ExportDate"]),
                        row["ClearanceStatus"],
                        one_line(row["ClearDate"]),
                        row["FileHash"],
                    ],
                )
                for row in self._rows
            ],
        )

    def _selected_row(self) -> Optional[Dict[str, Any]]:
        row_id = selected_id(self.tree)
        if row_id is None:
            messagebox.showinfo(APP_NAME, "Select an export first.", parent=self)
            return None
        return next((row for row in self._rows if row["ExportID"] == row_id), None)

    # -- actions -------------------------------------------------------------
    @guarded
    def on_export(self) -> None:
        values = FormDialog(
            self,
            "New audit export",
            EXPORT_FORM,
            {"record": crud.load_lookup("record"), "auditor": crud.load_lookup("auditor")},
            intro=(
                "Exports the selected version and all earlier versions, together with "
                "the initial inspection data, to one file for the auditor."
            ),
            save_text="Choose file...",
        ).show()
        if values is None:
            return
        config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save audit export",
            initialdir=str(config.EXPORT_DIR),
            initialfile=f"audit_export_record{values['RecordID']}_{stamp}.json",
            defaultextension=".json",
            filetypes=[("JSON file", "*.json")],
        )
        if not path:
            return
        services.create_audit_export(self.user, values["RecordID"], values["AuditorID"], path)
        self.refresh()
        messagebox.showinfo(
            APP_NAME, f"Export saved and logged.\n\n{path}", parent=self
        )

    @guarded
    def on_verify(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        path = filedialog.askopenfilename(
            parent=self,
            title=f"Choose the file for export #{row['ExportID']}",
            initialdir=str(config.EXPORT_DIR) if config.EXPORT_DIR.exists() else None,
            filetypes=[("JSON file", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        matches, stored, actual = services.verify_export_file(row["ExportID"], path)
        if matches:
            messagebox.showinfo(
                APP_NAME,
                f"The file is intact.\n\nIts SHA-256 matches the hash logged for "
                f"export #{row['ExportID']}.",
                parent=self,
            )
        else:
            messagebox.showwarning(
                APP_NAME,
                f"The file does NOT match export #{row['ExportID']}.\n"
                "It was changed, or it is a different file.\n\n"
                f"Logged hash:\n{stored}\n\nThis file:\n{actual}",
                parent=self,
            )

    @guarded
    def on_clearance(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        initial: Dict[str, Any] = {"ClearanceStatus": row["ClearanceStatus"]}
        if row["ClearDate"] is not None:
            initial["ClearDate"] = row["ClearDate"]
        values = FormDialog(
            self,
            f"Clearance of export #{row['ExportID']}",
            CLEARANCE_FORM,
            initial=initial,
            intro=(
                "Returned or Cleared needs the date the auditor returned the file or "
                "removed it from their system."
            ),
        ).show()
        if values is None:
            return
        services.set_clearance(
            self.user, row["ExportID"], values["ClearanceStatus"], values["ClearDate"]
        )
        self.refresh()
