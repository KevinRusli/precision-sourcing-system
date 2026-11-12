"""Test suite. Run with:  python -m unittest -v

The tests build their own database called <DB_NAME>_test, so they never
touch the data in your real database.
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from mysql.connector import Error

from app import config, db, installer

DEMO_PASSWORD = "Demo@2026"  # the shared demo password of the seeded accounts

config.settings.database = config.settings.database + "_test"

EXPORT_DIR = Path(tempfile.mkdtemp(prefix="sourcing_exports_"))
_installed = False


def ensure_database() -> None:
    """Build the test database once per test run."""
    global _installed
    if _installed:
        return
    try:
        installer.install(reset=True, export_dir=EXPORT_DIR, log=lambda *_: None)
    except Error as exc:
        message = f"MySQL is not available: {db.describe_error(exc)}"
        if os.environ.get("REQUIRE_DB") == "1":  # set in GitHub Actions
            raise RuntimeError(message) from exc
        raise unittest.SkipTest(message)
    _installed = True
