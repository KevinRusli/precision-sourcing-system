"""Generic tab: list, add, edit and delete rows of one table."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .. import APP_NAME, crud, services
from ..permissions import can
from ..tables import Table
from .widgets import (
    FormDialog, fill_tree, guarded, health_tag, make_tree, one_line, selected_id,
)

WIDTHS = {"long": 300, "fk": 210, "date": 110, "datetime": 140, "choice": 120,
          "int": 90, "decimal": 90}

ExtraColumn = Tuple[str, str, int]  # key, heading, width


class TableTab(ttk.Frame):
    """Shows one table. Buttons appear only for what the role may do.

    Optional extras, used by the Equipment and Maintenance tabs:
      extra_columns / extra_loader  read-only columns calculated by a query;
                                    the loader returns {row id: {key: value}}
      health_key                    column whose value colours the row
      on_change                     called after a row is added, changed or deleted
    """

    def __init__(
        self,
        parent: tk.Misc,
        table: Table,
        user: Dict[str, Any],
        extra_columns: Sequence[ExtraColumn] = (),
        extra_loader: Optional[Callable[[], Dict[int, Dict[str, Any]]]] = None,
        health_key: Optional[str] = None,
        on_change: Optional[Callable[[], None]] = None,
        padding: int = 14,
    ):
        super().__init__(parent, padding=padding)
        self.table = table
        self.user = user
        self.extra_columns = tuple(extra_columns)
        self.extra_loader = extra_loader
        self.health_key = health_key
        self.on_change = on_change
        # Set these from outside to show only some rows / prefill the Add form.
        self.row_filter: Optional[Callable[[Dict[str, Any]], bool]] = None
        self.add_defaults: Dict[str, Any] = {}

        role = user["Role"]
        self.can_create = can(role, table.name, "create")
        self.can_update = can(role, table.name, "update")
        self.can_delete = can(role, table.name, "delete")
        self._rows: List[Dict[str, Any]] = []
        self._extra: Dict[int, Dict[str, Any]] = {}
        self._lookups: Dict[str, List[Tuple[int, str]]] = {}
        self._build()

    def _build(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 10))
        if self.can_create:
            ttk.Button(bar, text="Add", style="Accent.TButton", command=self.on_add).pack(
                side="left", padx=(0, 6)
            )
        if self.can_update:
            ttk.Button(bar, text="Edit", command=self.on_edit).pack(side="left", padx=(0, 6))
        if self.can_delete:
            ttk.Button(bar, text="Delete", command=self.on_delete).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left")
        if not (self.can_create or self.can_update or self.can_delete):
            ttk.Label(bar, text="Read-only for your role", style="Muted.TLabel").pack(
                side="left", padx=12
            )

        self._search = tk.StringVar()
        self._search.trace_add("write", lambda *_: self.render())
        ttk.Entry(bar, textvariable=self._search, width=26).pack(side="right")
        ttk.Label(bar, text="Search", style="Muted.TLabel").pack(side="right", padx=(0, 6))

        columns = [("_id", "ID", 60, "e")]
        for column in self.table.columns:
            columns.append((column.name, column.label, WIDTHS.get(column.kind, 170), "w"))
        for key, heading, width in self.extra_columns:
            columns.append((key, heading, width, "w"))
        # Packed before the table so it stays visible when the window is small.
        self._count = ttk.Label(self, style="Muted.TLabel")
        self._count.pack(side="bottom", anchor="w", pady=(8, 0))

        frame, self.tree = make_tree(self, columns)
        frame.pack(fill="both", expand=True)
        if self.can_update:
            self.tree.bind("<Double-1>", lambda _event: self.on_edit())

    # -- data ----------------------------------------------------------------
    @guarded
    def refresh(self) -> None:
        keys = {column.lookup for column in self.table.columns if column.kind == "fk"}
        self._lookups = {key: crud.load_lookup(key) for key in keys if key}
        self._extra = self.extra_loader() if self.extra_loader else {}
        self._rows = crud.list_rows(self.table)
        self.render()

    def render(self) -> None:
        """Draw the loaded rows, applying the row filter and the search box."""
        labels = {key: dict(options) for key, options in self._lookups.items()}
        needle = self._search.get().strip().lower()
        candidates = [row for row in self._rows if not self.row_filter or self.row_filter(row)]
        shown = []
        for row in candidates:
            row_id = row[self.table.pk]
            extra = self._extra.get(row_id, {})
            values = [row_id]
            for column in self.table.columns:
                value = row[column.name]
                if column.kind == "fk" and value is not None:
                    values.append(labels.get(column.lookup, {}).get(value, f"#{value}"))
                else:
                    values.append(one_line(value))
            for key, _heading, _width in self.extra_columns:
                values.append(one_line(extra.get(key)))
            if needle and not any(needle in str(value).lower() for value in values):
                continue
            health = row.get(self.health_key, extra.get(self.health_key))
            shown.append((row_id, values, [health_tag(health)] if health else []))
        fill_tree(self.tree, shown)
        total = len(candidates)
        self._count.configure(
            text=f"{len(shown)} of {total} rows" if needle else f"{total} rows"
        )

    def current_row(self) -> Optional[Dict[str, Any]]:
        """The selected row as read from the database, or None."""
        row_id = selected_id(self.tree)
        return next((row for row in self._rows if row[self.table.pk] == row_id), None)

    def label_for(self, lookup: str, value: Any) -> str:
        """Readable name of a foreign key value, for example an employee's name."""
        return dict(self._lookups.get(lookup, [])).get(value, f"#{value}")

    def _need_selection(self) -> Any:
        row_id = selected_id(self.tree)
        if row_id is None:
            messagebox.showinfo(APP_NAME, "Select a row first.", parent=self)
        return row_id

    def _changed(self) -> None:
        self.refresh()
        if self.on_change:
            self.on_change()

    # -- actions -------------------------------------------------------------
    @guarded
    def on_add(self) -> None:
        services.authorize(self.user, self.table.name, "create")
        self.refresh()  # fresh dropdown options
        values = FormDialog(
            self, f"Add {self.table.singular}", self.table.columns, self._lookups,
            initial=dict(self.add_defaults), user=self.user,
        ).show()
        if values is None:
            return
        new_id = crud.insert_row(self.table, values)
        self._changed()
        self._select(new_id)

    @guarded
    def on_edit(self) -> None:
        row_id = self._need_selection()
        if row_id is None:
            return
        services.authorize(self.user, self.table.name, "update")
        row = crud.get_row(self.table, row_id)
        if row is None:
            self.refresh()
            raise services.ServiceError("That row no longer exists.")
        values = FormDialog(
            self, f"Edit {self.table.singular} #{row_id}", self.table.columns, self._lookups,
            initial=row, editing=True, user=self.user,
        ).show()
        if values is None:
            return
        crud.update_row(self.table, row_id, values)
        self._changed()
        self._select(row_id)

    @guarded
    def on_delete(self) -> None:
        row_id = self._need_selection()
        if row_id is None:
            return
        services.authorize(self.user, self.table.name, "delete")
        if not messagebox.askyesno(
            APP_NAME,
            f"Delete {self.table.singular} #{row_id}?\nThis cannot be undone.",
            icon="warning",
            parent=self,
        ):
            return
        crud.delete_row(self.table, row_id)
        self._changed()

    def _select(self, row_id: int) -> None:
        if self.tree.exists(str(row_id)):
            self.tree.selection_set(str(row_id))
            self.tree.see(str(row_id))
