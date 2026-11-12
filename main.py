"""Start the Precision Sourcing System GUI.

Usage:
    python main.py
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        import tkinter  # noqa: F401  (only to give a clear message when it is missing)
    except ImportError:
        print(
            "Tkinter is not installed for this Python.\n"
            "  Ubuntu/Debian: sudo apt install python3-tk\n"
            "  macOS (Homebrew): brew install python-tk\n"
            "  Windows: reinstall Python and tick 'tcl/tk and IDLE'."
        )
        return 1
    try:
        import mysql.connector  # noqa: F401
    except ImportError:
        print("The MySQL driver is missing. Run: pip install -r requirements.txt")
        return 1

    from app.gui.app import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
