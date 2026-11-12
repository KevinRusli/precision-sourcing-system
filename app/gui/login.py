"""Sign-in screen."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict

from .. import APP_NAME, db, services


class LoginFrame(ttk.Frame):
    def __init__(self, parent: tk.Misc, on_success: Callable[[Dict[str, Any]], None]):
        super().__init__(parent)
        self.on_success = on_success

        card = ttk.Frame(self, style="Card.TFrame", padding=32)
        card.place(relx=0.5, rely=0.45, anchor="center")

        ttk.Label(card, text=APP_NAME, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            card,
            text="Sign in with your employee name.",
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(4, 20))

        ttk.Label(card, text="Name", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        self._name_var = tk.StringVar()
        name_entry = ttk.Entry(card, textvariable=self._name_var, width=36)
        name_entry.grid(row=3, column=0, sticky="ew", pady=(4, 12))

        ttk.Label(card, text="Password", style="Card.TLabel").grid(row=4, column=0, sticky="w")
        self._password_var = tk.StringVar()
        password_entry = ttk.Entry(card, textvariable=self._password_var, show="*", width=36)
        password_entry.grid(row=5, column=0, sticky="ew", pady=(4, 6))

        self._message = ttk.Label(card, text="", style="Error.TLabel", wraplength=300)
        self._message.grid(row=6, column=0, sticky="w", pady=(2, 10))

        ttk.Button(card, text="Sign in", style="Accent.TButton", command=self._sign_in).grid(
            row=7, column=0, sticky="ew"
        )

        name_entry.bind("<Return>", lambda _event: password_entry.focus_set())
        password_entry.bind("<Return>", lambda _event: self._sign_in())
        name_entry.focus_set()

    def _sign_in(self) -> None:
        name = self._name_var.get().strip()
        password = self._password_var.get()
        if not name or not password:
            self._message.configure(text="Enter your name and password.")
            return
        try:
            user = services.authenticate(name, password)
        except Exception as exc:
            self._message.configure(text=db.describe_error(exc))
            return
        if user is None:
            self._password_var.set("")
            self._message.configure(text="Wrong name or password.")
            return
        self.on_success(user)
