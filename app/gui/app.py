"""Application window: switches between the sign-in screen and the main screen."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, Optional

from .. import APP_NAME, db
from .login import LoginFrame
from .main_window import MainFrame
from .style import apply_style


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1240x760")
        self.minsize(1000, 640)
        apply_style(self)
        self._screen: Optional[ttk.Frame] = None
        self.show_login()

    def _swap(self, screen: ttk.Frame) -> None:
        if self._screen is not None:
            self._screen.destroy()
        self._screen = screen
        screen.pack(fill="both", expand=True)

    def show_login(self) -> None:
        self._swap(LoginFrame(self, on_success=self.show_main))

    def show_main(self, user: Dict[str, Any]) -> None:
        self._swap(MainFrame(self, user, on_logout=self.show_login))


def run() -> int:
    """Check the database first, then open the window."""
    try:
        db.fetch_one("SELECT COUNT(*) AS total FROM Employee")
    except Exception as exc:
        message = db.describe_error(exc)
        print(f"Cannot start: {message}", file=sys.stderr)
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, message)
        root.destroy()
        return 1
    App().mainloop()
    return 0
