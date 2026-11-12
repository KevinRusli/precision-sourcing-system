"""Technical Records tab: append-only versions with history and comparison.

This is where the recursive relationship is used:
  * Amend            -> inserts a new row whose ParentRecordID is the old version
  * Version history  -> recursive CTE
  * Compare versions -> self-join
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from .. import APP_NAME, crud, services
from ..permissions import can
from ..tables import Column
from .widgets import FormDialog, ResultDialog, fill_tree, guarded, make_tree, one_line, selected_id

LIST_COLUMNS = [
    ("id", "ID", 45, "e"),
    ("resource", "Resource", 180, "w"),
    ("version", "Version", 75, "center"),
    ("parent", "Parent ID", 85, "center"),
    ("latest", "Latest", 65, "center"),
    ("spec", "Specification", 270, "w"),
    ("reason", "Change reason", 200, "w"),
    ("created", "Created at", 135, "w"),
    ("by", "Created by", 90, "w"),
]

HISTORY_COLUMNS = [
    ("version", "Version", 75, "center"),
    ("id", "Record ID", 90, "center"),
    ("parent", "Parent ID", 85, "center"),
    ("steps", "Steps back", 95, "center"),
    ("spec", "Specification", 260, "w"),
    ("reason", "Change reason", 200, "w"),
    ("created", "Created at", 135, "w"),
    ("by", "Created by", 90, "w"),
]

COMPARE_COLUMNS = [
    ("version", "Version", 75, "center"),
    ("current", "Current specification", 320, "w"),
    ("reason", "Change reason", 220, "w"),
    ("previous_version", "Previous version", 140, "center"),
    ("previous", "Previous specification", 340, "w"),
]

SPECIFICATION = Column("SpecificationData", "Specification", kind="long")
NEW_RECORD_FORM = (Column("ResourceID", "Resource", kind="fk", lookup="resource"), SPECIFICATION)
AMEND_FORM = (SPECIFICATION, Column("ChangeReason", "Change reason", kind="long"))


class TechnicalRecordTab(ttk.Frame):
    def __init__(self, parent: tk.Misc, user: Dict[str, Any]):
        super().__init__(parent, padding=14)
        self.user = user
        self.can_create = can(user["Role"], "TechnicalRecord", "create")
        self._rows: List[Dict[str, Any]] = []
        self._build()

    def _build(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 10))
        if self.can_create:
            ttk.Button(bar, text="New record", style="Accent.TButton", command=self.on_new).pack(
                side="left", padx=(0, 6)
            )
            ttk.Button(bar, text="Amend (new version)", command=self.on_amend).pack(
                side="left", padx=(0, 6)
            )
        ttk.Button(bar, text="Version history", command=self.on_history).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Compare versions", command=self.on_compare).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left")

        self._latest_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            bar, text="Latest versions only", variable=self._latest_only, command=self._render
        ).pack(side="right")

        ttk.Label(
            self,
            style="Muted.TLabel",
            text=(
                "Records are never edited or deleted. An amendment adds a new version "
                "that points to the one it replaces (Parent ID)."
            ),
        ).pack(side="bottom", anchor="w", pady=(8, 0))

        frame, self.tree = make_tree(self, LIST_COLUMNS)
        frame.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda _event: self.on_history())

    # -- data ----------------------------------------------------------------
    @guarded
    def refresh(self) -> None:
        self._rows = services.list_records()
        self._render()

    def _render(self) -> None:
        shown = []
        for row in self._rows:
            if self._latest_only.get() and not row["IsLatest"]:
                continue
            shown.append((
                row["RecordID"],
                [
                    row["RecordID"],
                    row["ResourceName"],
                    f"v{row['VersionNumber']}",
                    one_line(row["ParentRecordID"]),
                    "yes" if row["IsLatest"] else "",
                    one_line(row["SpecificationData"]),
                    one_line(row["ChangeReason"]),
                    one_line(row["CreatedAt"]),
                    row["CreatedBy"],
                ],
            ))
        fill_tree(self.tree, shown)

    def _selected_row(self) -> Optional[Dict[str, Any]]:
        row_id = selected_id(self.tree)
        if row_id is None:
            messagebox.showinfo(APP_NAME, "Select a technical record first.", parent=self)
            return None
        return next((row for row in self._rows if row["RecordID"] == row_id), None)

    def _select(self, row_id: int) -> None:
        if self.tree.exists(str(row_id)):
            self.tree.selection_set(str(row_id))
            self.tree.see(str(row_id))

    # -- actions -------------------------------------------------------------
    @guarded
    def on_new(self) -> None:
        values = FormDialog(
            self,
            "New technical record",
            NEW_RECORD_FORM,
            {"resource": crud.load_lookup("resource")},
            intro="Creates version 1 for a resource that has no technical record yet.",
            save_text="Create version 1",
        ).show()
        if values is None:
            return
        new_id = services.create_first_version(
            self.user, values["ResourceID"], values["SpecificationData"]
        )
        self.refresh()
        self._select(new_id)

    @guarded
    def on_amend(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        if not row["IsLatest"]:
            raise services.ServiceError(
                "Only the latest version can be amended. Select the row marked Latest."
            )
        next_version = row["VersionNumber"] + 1
        values = FormDialog(
            self,
            f"Amend {row['ResourceName']}",
            AMEND_FORM,
            initial={"SpecificationData": row["SpecificationData"]},
            intro=(
                f"Saves a new version v{next_version}. "
                f"Version v{row['VersionNumber']} stays in the history unchanged."
            ),
            save_text=f"Save as v{next_version}",
        ).show()
        if values is None:
            return
        new_id = services.amend_record(
            self.user, row["RecordID"], values["SpecificationData"], values["ChangeReason"]
        )
        self.refresh()
        self._select(new_id)

    @guarded
    def on_history(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        history = services.version_history(row["RecordID"])
        rows = [
            (
                item["RecordID"],
                [
                    f"v{item['VersionNumber']}",
                    item["RecordID"],
                    one_line(item["ParentRecordID"]),
                    item["StepsBack"],
                    one_line(item["SpecificationData"]),
                    one_line(item["ChangeReason"]),
                    one_line(item["CreatedAt"]),
                    item["CreatedBy"],
                ],
            )
            for item in history
        ]
        ResultDialog(
            self,
            f"Version history: {row['ResourceName']} v{row['VersionNumber']}",
            "Recursive CTE. It starts at the selected version and keeps following "
            "ParentRecordID until it reaches version 1, so the whole audit trail comes "
            "back in one query.",
            services.HISTORY_SQL.replace("%s", str(row["RecordID"])),
            HISTORY_COLUMNS,
            rows,
        ).show()

    @guarded
    def on_compare(self) -> None:
        row = self._selected_row()
        if row is None:
            return
        comparison = services.compare_with_previous(row["ResourceID"])
        rows = [
            (
                item["RecordID"],
                [
                    f"v{item['VersionNumber']}",
                    one_line(item["CurrentSpecification"]),
                    one_line(item["ChangeReason"]),
                    f"v{item['PreviousVersion']}" if item["PreviousVersion"] else "",
                    one_line(item["PreviousSpecification"]),
                ],
            )
            for item in comparison
        ]
        ResultDialog(
            self,
            f"Compare versions: {row['ResourceName']}",
            "Self-join. TechnicalRecord is joined to itself so every version sits next "
            "to the version it replaced. Version 1 has no previous version.",
            services.COMPARE_SQL.replace("%s", str(row["ResourceID"])),
            COMPARE_COLUMNS,
            rows,
        ).show()
