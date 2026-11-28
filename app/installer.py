"""Create the database, tables, triggers and sample data."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Optional

from . import config, db, services

SQL_DIR = config.PROJECT_ROOT / "sql"
SCRIPTS = ("01_schema.sql", "02_triggers.sql", "03_seed.sql", "05_indexes.sql")


class AlreadyInstalled(Exception):
    """The database already has tables and --reset was not given."""


def install(reset: bool = False, export_dir: Optional[Path] = None, log=print) -> None:
    """Build the database from the scripts in sql/.

    reset=True drops the existing database first (all data is lost).
    """
    name = config.settings.database
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"DB_NAME may only contain letters, digits and underscores: {name!r}")

    connection = db.connect(use_database=False)
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", (name,)
        )
        table_count = cursor.fetchone()[0]
        if table_count and not reset:
            raise AlreadyInstalled(
                f"Database '{name}' already has {table_count} tables. "
                "Run again with --reset to delete it and start fresh."
            )
        if reset:
            log(f"Dropping database {name} ...")
            cursor.execute(f"DROP DATABASE IF EXISTS `{name}`")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
        cursor.execute(f"USE `{name}`")

        for script in SCRIPTS:
            log(f"Running sql/{script} ...")
            text = (SQL_DIR / script).read_text(encoding="utf-8")
            for statement in db.split_sql(text):
                cursor.execute(statement)
            connection.commit()
    finally:
        cursor.close()
        connection.close()

    _create_demo_exports(export_dir or config.EXPORT_DIR, log)
    log(f"Done. Database '{name}' is ready.")


def _create_demo_exports(export_dir: Path, log) -> None:
    """Log two real exports so the Audit Exports tab is not empty.

    They go through the same code as the GUI, so the stored hashes match
    real files that you can check with the Verify button.
    """
    kevin = services.get_employee(1)
    darryl = services.get_employee(5)

    # Titanium blade v3 sent to Nadia Lim: still with the auditor.
    services.create_audit_export(kevin, 3, 6, export_dir / "demo_export_blade_blank_v3.json")
    # Retaining bolt v2 sent to Farid Osman: audit finished and cleared.
    cleared_id = services.create_audit_export(
        kevin, 5, 7, export_dir / "demo_export_retaining_bolt_v2.json"
    )
    services.set_clearance(darryl, cleared_id, "Cleared", date.today())
    log(f"Wrote 2 demo export files to {export_dir}")
