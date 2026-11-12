"""Reusable building blocks: tables, modal dialogs and the generic form."""
from __future__ import annotations

import functools
import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .. import APP_NAME, db
from ..services import ServiceError
from ..tables import DATE_FORMAT, DATETIME_FORMAT, Column, format_value
from . import style

TreeColumn = Tuple[str, str, int, str]  # key, heading, width, anchor


def guarded(method: Callable) -> Callable:
    """Show database and validation errors in a message box instead of crashing."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except ServiceError as exc:
            messagebox.showwarning(APP_NAME, str(exc), parent=self)
        except Exception as exc:  # database errors, file errors
            messagebox.showerror(APP_NAME, db.describe_error(exc), parent=self)
        return None

    return wrapper


def make_tree(
    parent: tk.Misc, columns: Sequence[TreeColumn], height: int = 5
) -> Tuple[ttk.Frame, ttk.Treeview]:
    """A table with scrollbars. Returns (container frame, treeview).

    height = the smallest number of rows to ask for. The table still grows
    when its container gives it more space.
    """
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(
        frame, columns=[column[0] for column in columns], show="headings",
        selectmode="browse", height=height,
    )
    for key, heading, width, anchor in columns:
        tree.heading(key, text=heading, anchor=anchor)
        tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=width >= 200)
    vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree.tag_configure("stripe", background=style.STRIPE)
    for health, colour in style.HEALTH_COLOURS.items():
        tree.tag_configure(health_tag(health), foreground=colour)
    return frame, tree


def health_tag(health: Any) -> str:
    """Name of the row tag that colours a row by equipment health."""
    return f"health:{health}"


def fill_tree(tree: ttk.Treeview, rows: Sequence[Sequence[Any]]) -> None:
    """Replace the content of a table.

    rows = [(row id, values), ...] or [(row id, values, extra tags), ...].
    The selected row stays selected when it still exists after the reload.
    """
    previous = tree.selection()
    tree.delete(*tree.get_children())
    for index, row in enumerate(rows):
        row_id, values = row[0], row[1]
        tags = list(row[2]) if len(row) > 2 else []
        if index % 2:
            tags.append("stripe")
        tree.insert("", "end", iid=str(row_id), values=list(values), tags=tags)
    if previous and tree.exists(previous[0]):
        tree.selection_set(previous[0])


def selected_id(tree: ttk.Treeview) -> Optional[int]:
    selection = tree.selection()
    return int(selection[0]) if selection else None


def one_line(value: Any) -> str:
    """Cell text: formatted and without line breaks."""
    return " ".join(format_value(value).split())


def unique_labels(options: Sequence[Tuple[int, str]]) -> List[Tuple[int, str]]:
    """Make dropdown labels unique by adding the id to duplicates."""
    counts: Dict[str, int] = {}
    for _, label in options:
        counts[label] = counts.get(label, 0) + 1
    return [
        (key, label if counts[label] == 1 else f"{label}  (#{key})") for key, label in options
    ]


class Dialog(tk.Toplevel):
    """Modal window. Subclasses fill self.body and set self.result."""

    def __init__(self, parent: tk.Misc, title: str, resizable: bool = False):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(background=style.PAGE)
        self.transient(parent.winfo_toplevel())
        self.resizable(resizable, resizable)
        self.result: Any = None
        self.start_size: Optional[Tuple[int, int]] = None  # fixed start size, or fit the content
        self.body = ttk.Frame(self, padding=18)
        self.body.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda _event: self.destroy())

    def show(self) -> Any:
        """Display the dialog, wait until it closes and return self.result."""
        self.update_idletasks()
        owner = self.master.winfo_toplevel()
        width, height = self.start_size or (self.winfo_reqwidth(), self.winfo_reqheight())
        x = max(owner.winfo_rootx() + (owner.winfo_width() - width) // 2, 0)
        y = max(owner.winfo_rooty() + (owner.winfo_height() - height) // 3, 0)
        self.geometry(f"{width}x{height}+{x}+{y}" if self.start_size else f"+{x}+{y}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.focus_set()
        self.wait_window()
        return self.result


class FormDialog(Dialog):
    """A form generated from Column definitions.

    show() returns a dict {column name: value} or None when cancelled.
    """

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        columns: Sequence[Column],
        lookups: Optional[Dict[str, List[Tuple[int, str]]]] = None,
        initial: Optional[Dict[str, Any]] = None,
        editing: bool = False,
        user: Optional[Dict[str, Any]] = None,
        intro: Optional[str] = None,
        save_text: str = "Save",
    ):
        super().__init__(parent, title)
        self.columns = columns
        self.lookups = lookups or {}
        self.editing = editing
        self.user = user
        self._readers: Dict[str, Callable[[], Any]] = {}
        self._first_widget: Optional[tk.Widget] = None
        initial = initial or {}

        body = self.body
        body.columnconfigure(1, weight=1)
        row = 0
        if intro:
            ttk.Label(body, text=intro, style="Muted.TLabel", wraplength=520, justify="left").grid(
                row=row, column=0, columnspan=3, sticky="w", pady=(0, 12)
            )
            row += 1
        for column in columns:
            text = column.label + (" *" if column.required else "")
            ttk.Label(body, text=text).grid(row=row, column=0, sticky="nw", padx=(0, 14), pady=6)
            locked = editing and not column.editable
            widget = self._add_field(column, self._start_value(column, initial), locked)
            widget.grid(row=row, column=1, sticky="ew", pady=4)
            hint = self._hint(column, locked)
            if hint:
                ttk.Label(body, text=hint, style="Muted.TLabel").grid(
                    row=row, column=2, sticky="w", padx=(10, 0)
                )
            if self._first_widget is None and not locked:
                self._first_widget = widget
            row += 1

        buttons = ttk.Frame(body)
        buttons.grid(row=row, column=0, columnspan=3, sticky="e", pady=(16, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text=save_text, style="Accent.TButton", command=self._save).pack(
            side="left"
        )
        if self._first_widget is not None:
            self.after(50, self._first_widget.focus_set)

    # -- field construction ------------------------------------------------
    def _start_value(self, column: Column, initial: Dict[str, Any]) -> Any:
        if column.name in initial:
            return initial[column.name]
        if column.default == "today":
            return date.today()
        if column.default == "now":
            return datetime.now().replace(second=0, microsecond=0)
        if column.default == "current_user":
            return self.user["EmployeeID"] if self.user else None
        return column.default

    @staticmethod
    def _hint(column: Column, locked: bool) -> str:
        if locked:
            return "locked after creation"
        if column.kind == "date":
            return "YYYY-MM-DD"
        if column.kind == "datetime":
            return "YYYY-MM-DD HH:MM"
        return ""

    def _add_field(self, column: Column, value: Any, locked: bool) -> tk.Widget:
        if column.kind == "fk":
            return self._add_dropdown(column, value, locked)
        if column.kind == "choice":
            variable = tk.StringVar(value=value or "")
            widget = ttk.Combobox(
                self.body, textvariable=variable, values=list(column.choices),
                state="disabled" if locked else "readonly", width=46,
            )
            self._readers[column.name] = lambda: column.parse(variable.get())
            return widget
        if column.kind == "long":
            widget = tk.Text(
                self.body, height=4, width=48, wrap="word", relief="flat", borderwidth=0,
                highlightthickness=1, highlightbackground=style.LINE,
                highlightcolor=style.ACCENT, font="TkTextFont", padx=6, pady=5,
            )
            widget.insert("1.0", format_value(value))
            widget.bind("<Tab>", self._focus_next)
            if locked:
                widget.configure(state="disabled", background=style.PAGE, foreground=style.MUTED)
            self._readers[column.name] = lambda: column.parse(widget.get("1.0", "end"))
            return widget

        if isinstance(value, datetime):
            shown = value.strftime(DATETIME_FORMAT)
        elif isinstance(value, date):
            shown = value.strftime(DATE_FORMAT)
        else:
            shown = format_value(value)
        variable = tk.StringVar(value=shown)
        widget = ttk.Entry(self.body, textvariable=variable, width=48)
        if locked:
            widget.configure(state="disabled")
        self._readers[column.name] = lambda: column.parse(variable.get())
        return widget

    def _add_dropdown(self, column: Column, value: Any, locked: bool) -> tk.Widget:
        options = unique_labels(self.lookups.get(column.lookup or "", []))
        label_by_id = dict(options)
        if value is not None and value not in label_by_id and (self.editing or locked):
            # Keep the stored value selectable even if it is not in the list.
            options = options + [(value, f"#{value}")]
            label_by_id[value] = f"#{value}"
        id_by_label = {label: key for key, label in options}
        variable = tk.StringVar(value=label_by_id.get(value, ""))
        widget = ttk.Combobox(
            self.body, textvariable=variable, values=[label for _, label in options],
            state="disabled" if locked else "readonly", width=46,
        )

        def read() -> Any:
            chosen = id_by_label.get(variable.get())
            if chosen is None and column.required:
                raise ValueError(f"Choose a value for {column.label}.")
            return chosen

        self._readers[column.name] = read
        return widget

    @staticmethod
    def _focus_next(event: tk.Event) -> str:
        event.widget.tk_focusNext().focus_set()
        return "break"

    # -- saving ------------------------------------------------------------
    def collect(self) -> Dict[str, Any]:
        """Validate every editable field. Raises ValueError with a message."""
        values: Dict[str, Any] = {}
        for column in self.columns:
            if self.editing and not column.editable:
                continue
            values[column.name] = self._readers[column.name]()
        return values

    def _save(self) -> None:
        try:
            self.result = self.collect()
        except ValueError as exc:
            messagebox.showwarning(APP_NAME, str(exc), parent=self)
            return
        self.destroy()


class ResultDialog(Dialog):
    """Shows a query result together with the SQL that produced it."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        note: str,
        sql: str,
        columns: Sequence[TreeColumn],
        rows: Sequence[Tuple[Any, Sequence[Any]]],
    ):
        super().__init__(parent, title, resizable=True)
        self.start_size = (1020, 640)
        self.minsize(720, 480)
        body = self.body
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)

        ttk.Label(body, text=note, style="Muted.TLabel", wraplength=960, justify="left").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(body, text="SQL used", style="Bold.TLabel").grid(
            row=1, column=0, sticky="w", pady=(12, 4)
        )
        sql_frame = ttk.Frame(body)
        sql_frame.grid(row=2, column=0, sticky="ew")
        sql_frame.columnconfigure(0, weight=1)
        sql_text = sql.strip()
        sql_box = tk.Text(
            sql_frame, height=min(sql_text.count("\n") + 1, 11), wrap="none", font="TkFixedFont",
            background="#f8fafc", relief="flat", borderwidth=0, padx=8, pady=6,
            highlightthickness=1, highlightbackground=style.LINE, highlightcolor=style.LINE,
        )
        sql_box.insert("1.0", sql_text)
        sql_box.configure(state="disabled")
        sql_scroll = ttk.Scrollbar(sql_frame, orient="vertical", command=sql_box.yview)
        sql_box.configure(yscrollcommand=sql_scroll.set)
        sql_box.grid(row=0, column=0, sticky="ew")
        sql_scroll.grid(row=0, column=1, sticky="ns")

        frame, tree = make_tree(body, columns)
        frame.grid(row=3, column=0, sticky="nsew", pady=(12, 0))
        fill_tree(tree, rows)

        footer = ttk.Frame(body)
        footer.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        ttk.Label(footer, text=f"{len(rows)} row(s)", style="Muted.TLabel").pack(side="left")
        ttk.Button(footer, text="Close", command=self.destroy).pack(side="right")
