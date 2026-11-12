"""Generic create / read / update / delete for the tables in tables.py.

Table and column names come only from the fixed metadata in tables.py.
Values typed by users are always passed as query parameters.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from . import db
from .tables import LOOKUPS, Table


def list_rows(table: Table) -> List[Dict[str, Any]]:
    columns = ", ".join(f"`{column.name}`" for column in table.columns)
    return db.fetch_all(
        f"SELECT `{table.pk}`, {columns} FROM `{table.name}` ORDER BY `{table.pk}`"
    )


def get_row(table: Table, row_id: int) -> Optional[Dict[str, Any]]:
    columns = ", ".join(f"`{column.name}`" for column in table.columns)
    return db.fetch_one(
        f"SELECT `{table.pk}`, {columns} FROM `{table.name}` WHERE `{table.pk}` = %s",
        (row_id,),
    )


def insert_row(table: Table, values: Dict[str, Any]) -> int:
    names = list(values)
    columns = ", ".join(f"`{name}`" for name in names)
    placeholders = ", ".join(["%s"] * len(names))
    return db.execute(
        f"INSERT INTO `{table.name}` ({columns}) VALUES ({placeholders})",
        [values[name] for name in names],
    )


def update_row(table: Table, row_id: int, values: Dict[str, Any]) -> None:
    if not values:
        return
    names = list(values)
    assignments = ", ".join(f"`{name}` = %s" for name in names)
    db.execute(
        f"UPDATE `{table.name}` SET {assignments} WHERE `{table.pk}` = %s",
        [values[name] for name in names] + [row_id],
    )


def delete_row(table: Table, row_id: int) -> None:
    db.execute(f"DELETE FROM `{table.name}` WHERE `{table.pk}` = %s", (row_id,))


def load_lookup(key: str) -> List[Tuple[int, str]]:
    """(id, label) pairs for a foreign key dropdown."""
    return [(row["id"], row["label"]) for row in db.fetch_all(LOOKUPS[key])]
