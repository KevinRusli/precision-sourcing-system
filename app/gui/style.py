"""Colours, fonts and ttk styles shared by every screen."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

INK = "#16213a"  # header and headings
PAGE = "#f3f5f8"  # window background
CARD = "#ffffff"
LINE = "#d5dbe5"
MUTED = "#5d6880"
ACCENT = "#0f766e"
ACCENT_DARK = "#0b5a54"
STRIPE = "#f1f5f9"
SELECTED = "#cfe8e5"
DANGER = "#b42318"

# Text colour of a row, by equipment health.
HEALTH_COLOURS = {
    "Good": "#15803d",
    "Fair": "#b45309",
    "Poor": "#c2410c",
    "Out of Service": "#b42318",
    "Not serviced yet": MUTED,
}


def apply_style(root: tk.Misc) -> None:
    root.configure(background=PAGE)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name).configure(size=10)
    base = tkfont.nametofont("TkDefaultFont")
    family = base.actual("family")
    bold = (family, 10, "bold")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=PAGE, foreground=INK, bordercolor=LINE,
                    lightcolor=LINE, darkcolor=LINE, focuscolor=ACCENT)

    style.configure("TFrame", background=PAGE)
    style.configure("Card.TFrame", background=CARD, relief="solid", borderwidth=1)
    style.configure("Header.TFrame", background=INK)
    style.configure("TLabel", background=PAGE, foreground=INK)
    style.configure("Card.TLabel", background=CARD)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Bold.TLabel", font=bold)
    style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    style.configure("Error.TLabel", background=CARD, foreground=DANGER)
    style.configure("Title.TLabel", background=CARD, font=(family, 16, "bold"))
    style.configure("Header.TLabel", background=INK, foreground="#ffffff", font=(family, 12, "bold"))
    style.configure("HeaderUser.TLabel", background=INK, foreground="#c9d3e6")

    style.configure("TButton", padding=(12, 6), width=-8, background=CARD, relief="flat",
                    borderwidth=1)
    style.map("TButton",
              background=[("disabled", PAGE), ("active", "#e8edf4")],
              foreground=[("disabled", "#9aa4b5")])
    style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff", font=bold)
    style.map("Accent.TButton",
              background=[("disabled", "#9fc5c1"), ("active", ACCENT_DARK)],
              foreground=[("disabled", "#eef5f4")])
    style.configure("Header.TButton", background="#26345a", foreground="#ffffff", bordercolor=INK)
    style.map("Header.TButton", background=[("active", "#33456f")])

    style.configure("TEntry", fieldbackground=CARD, padding=5)
    style.configure("TCombobox", fieldbackground=CARD, padding=4)
    # The clam theme draws a focused read-only dropdown as white text on blue.
    # The field is white here, so the text colour must be set as well.
    style.map("TCombobox",
              foreground=[("disabled", "#9aa4b5"), ("readonly", INK)],
              fieldbackground=[("readonly", CARD), ("disabled", PAGE)],
              selectbackground=[("readonly", CARD)],
              selectforeground=[("readonly", INK)])
    style.configure("TCheckbutton", background=PAGE)
    style.configure("TScrollbar", background="#c7cfdc", troughcolor=PAGE, bordercolor=PAGE,
                    arrowcolor=MUTED, relief="flat")
    style.map("TScrollbar", background=[("active", "#aeb8c9")])

    style.configure("TNotebook", background=PAGE, borderwidth=0)
    style.configure("TNotebook.Tab", padding=(14, 8), background="#e3e8f0", foreground=MUTED)
    style.map("TNotebook.Tab",
              background=[("selected", CARD)],
              foreground=[("selected", INK)])

    style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=INK,
                    rowheight=28, borderwidth=0)
    style.map("Treeview",
              background=[("selected", SELECTED)],
              foreground=[("selected", INK)])
    style.configure("Treeview.Heading", background="#e3e8f0", foreground=INK,
                    font=bold, relief="flat", padding=(6, 6))
    style.map("Treeview.Heading", background=[("active", "#d7deea")])
