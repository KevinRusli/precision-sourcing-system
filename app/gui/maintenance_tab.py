"""Maintenance tab.

Top:    current health of every piece of equipment (taken from its latest job).
Bottom: the maintenance records, with the full story of the selected one:
        which part was worked on, the problem found, the work done to solve
        it and the health afterwards.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any, Dict, Optional

from .. import services
from ..tables import TABLES, format_value
from . import style
from .table_tab import TableTab
from .widgets import fill_tree, guarded, health_tag, make_tree, one_line, selected_id

HEALTH_COLUMNS = [
    ("name", "Equipment", 200, "w"),
    ("type", "Type", 165, "w"),
    ("health", "Current health", 130, "w"),
    ("last", "Last maintenance", 140, "w"),
    ("part", "Last part worked on", 170, "w"),
    ("problem", "Latest problem", 295, "w"),
    ("jobs", "Jobs", 60, "center"),
]

HINT_ALL = "Select a machine to see only its maintenance records."


class MaintenanceTab(ttk.Frame):
    def __init__(self, parent: tk.Misc, user: Dict[str, Any]):
        super().__init__(parent, padding=14)
        self.user = user

        # -- equipment health -------------------------------------------------
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Equipment health", style="Bold.TLabel").pack(side="left")
        self._hint = ttk.Label(top, text=HINT_ALL, style="Muted.TLabel")
        self._hint.pack(side="left", padx=12)
        ttk.Button(top, text="Show all records", command=self.show_all).pack(side="right")

        frame, self.health_tree = make_tree(self, HEALTH_COLUMNS, height=4)
        frame.pack(fill="x", pady=(6, 14))
        self.health_tree.bind("<<TreeviewSelect>>", lambda _event: self._apply_filter())

        # -- records and the selected record ---------------------------------
        bottom = ttk.Frame(self)
        bottom.pack(fill="both", expand=True)
        bottom.columnconfigure(0, weight=1)
        bottom.rowconfigure(1, weight=1)
        ttk.Label(bottom, text="Maintenance records", style="Bold.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        ttk.Label(bottom, text="Selected record", style="Bold.TLabel").grid(
            row=0, column=1, sticky="w", padx=(14, 0), pady=(0, 6)
        )
        self.records = TableTab(
            bottom, TABLES["MaintenanceRecord"], user,
            health_key="HealthAfter", on_change=self._load_health, padding=0,
        )
        self.records.grid(row=1, column=0, sticky="nsew")
        self.tree = self.records.tree

        self._bold = tkfont.nametofont("TkTextFont").copy()
        self._bold.configure(weight="bold")
        side = ttk.Frame(bottom)
        side.grid(row=1, column=1, sticky="ns", padx=(14, 0))
        side.rowconfigure(0, weight=1)
        self.detail = tk.Text(
            side, width=40, height=8, wrap="word", relief="flat", borderwidth=0,
            highlightthickness=1, highlightbackground=style.LINE, highlightcolor=style.LINE,
            background=style.CARD, foreground=style.INK, font="TkTextFont",
            padx=12, pady=10, cursor="arrow", state="disabled",
        )
        scroll = ttk.Scrollbar(side, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=scroll.set)
        self.detail.grid(row=0, column=0, sticky="ns")
        scroll.grid(row=0, column=1, sticky="ns")
        self.detail.tag_configure("label", foreground=style.MUTED, spacing1=8)
        self.detail.tag_configure("muted", foreground=style.MUTED)
        for health, colour in style.HEALTH_COLOURS.items():
            self.detail.tag_configure(health_tag(health), foreground=colour, font=self._bold)
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._show_detail(), add="+")
        self._show_detail()

    # -- data ----------------------------------------------------------------
    def refresh(self) -> None:
        self._load_health()
        self.records.refresh()
        self._apply_filter()

    @guarded
    def _load_health(self) -> None:
        rows = []
        for item in services.equipment_health():
            health = item["CurrentHealth"]
            rows.append((
                item["EquipmentID"],
                [
                    item["EquipmentName"],
                    item["EquipmentType"],
                    health,
                    one_line(item["LastMaintenance"]),
                    one_line(item["LastPartServiced"]),
                    one_line(item["LastProblem"]),
                    item["JobCount"],
                ],
                [health_tag(health)],
            ))
        fill_tree(self.health_tree, rows)

    def _apply_filter(self) -> None:
        """Show only the records of the machine selected in the health table."""
        equipment_id = selected_id(self.health_tree)
        if equipment_id is None:
            self.records.row_filter = None
            self.records.add_defaults = {}
            self._hint.configure(text=HINT_ALL)
        else:
            self.records.row_filter = lambda row: row["EquipmentID"] == equipment_id
            self.records.add_defaults = {"EquipmentID": equipment_id}  # prefill the Add form
            name = self.health_tree.set(str(equipment_id), "name")
            self._hint.configure(text=f"Showing the records of {name}.")
        self.records.render()
        self._show_detail()

    def show_all(self) -> None:
        self.health_tree.selection_remove(*self.health_tree.selection())
        self._apply_filter()

    def _show_detail(self) -> None:
        """Write the full text of the selected record into the side panel."""
        row: Optional[Dict[str, Any]] = self.records.current_row()
        text = self.detail
        text.configure(state="normal")
        text.delete("1.0", "end")
        if row is None:
            text.insert(
                "end",
                "Select a maintenance record to read the full problem and the work "
                "done to solve it.",
                "muted",
            )
        else:
            health = row["HealthAfter"]
            fields = [
                ("Equipment", self.records.label_for("equipment", row["EquipmentID"]), ""),
                ("Engineer, date and type of work",
                 f"{self.records.label_for('engineer', row['EmployeeID'])}  |  "
                 f"{format_value(row['MaintenanceDate'])}  |  {row['MaintenanceType']}", ""),
                ("Part changed or fixed", row["PartServiced"] or "Not specified", ""),
                ("Problem found", row["ProblemFound"], ""),
                ("Work done to solve it", row["WorkDescription"], ""),
                ("Health after the work", health, health_tag(health)),
            ]
            for index, (label, value, tag) in enumerate(fields):
                text.insert("end", ("\n" if index else "") + label + "\n", "label")
                text.insert("end", str(value), tag)
        text.configure(state="disabled")
