"""MySQL access layer. Every query in the app goes through this module."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Sequence

import mysql.connector
from mysql.connector import Error

from . import config


def connect(use_database: bool = True):
    """Open a new MySQL connection using the settings in config.py."""
    settings = config.settings
    params: Dict[str, Any] = {
        "host": settings.host,
        "port": settings.port,
        "user": settings.user,
        "password": settings.password,
        "charset": "utf8mb4",
        "connection_timeout": 8,
    }
    if use_database:
        params["database"] = settings.database
    return mysql.connector.connect(**params)


@contextmanager
def transaction() -> Iterator[Any]:
    """Yield a dictionary cursor. Commit on success, roll back on error."""
    connection = connect()
    cursor = connection.cursor(dictionary=True)
    try:
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


def fetch_all(sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def fetch_one(sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: Sequence[Any] = ()) -> int:
    """Run an INSERT, UPDATE or DELETE. Returns the new row id for inserts."""
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.lastrowid


def split_sql(script: str) -> Iterator[str]:
    """Split a .sql script into statements, honouring DELIMITER lines.

    Needed because trigger bodies contain semicolons, so the script cannot
    simply be split on ';'.
    """
    delimiter = ";"
    buffer: List[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if not buffer and (not stripped or stripped.startswith("--")):
            continue
        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split(None, 1)[1].strip()
            continue
        buffer.append(line)
        if stripped.endswith(delimiter):
            statement = "\n".join(buffer).rstrip()[: -len(delimiter)].strip()
            if statement:
                yield statement
            buffer = []
    leftover = "\n".join(buffer).strip()
    if leftover:
        yield leftover


def describe_error(exc: BaseException) -> str:
    """Turn a database error into a message a user can act on."""
    if not isinstance(exc, Error):
        return str(exc)

    settings = config.settings
    code = exc.errno
    if code == 1644:  # SIGNAL raised by one of our triggers
        return exc.msg
    if code == 1451:
        return "This row is still used by other records, so it cannot be deleted or changed."
    if code == 1452:
        return "The selected related record does not exist any more. Refresh and try again."
    if code == 1062:
        if "uq_report_equipment" in exc.msg:
            return "This equipment already has an initial report."
        if "uq_record" in exc.msg:
            return "That version already exists. Refresh and amend the latest version."
        if "uq_employee_fullname" in exc.msg:
            return "An employee with this name already exists."
        return "A record with the same unique value already exists."
    if code == 3819:
        return "One of the values is not allowed for that field."
    if code == 1045:
        return (
            f"MySQL rejected the login for user '{settings.user}'. "
            "Check DB_USER and DB_PASSWORD in your .env file."
        )
    if code == 1049:
        return (
            f"Database '{settings.database}' does not exist yet. "
            "Run: python setup_db.py"
        )
    if code == 1146:
        return "The tables are missing. Run: python setup_db.py --reset"
    if code in (2003, 2002, 2005):
        return (
            f"Cannot reach MySQL at {settings.host}:{settings.port}. "
            "Make sure the MySQL server is running and check your .env file."
        )
    if code == 1419:
        return (
            "This MySQL user is not allowed to create triggers while binary "
            "logging is on. Use the root account in .env, or ask an admin to run: "
            "SET GLOBAL log_bin_trust_function_creators = 1;"
        )
    return exc.msg or str(exc)
