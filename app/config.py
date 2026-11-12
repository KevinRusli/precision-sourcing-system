"""Database settings, read from environment variables or a local .env file.

Environment variables win over the .env file, so the same code runs on
your laptop (.env) and in GitHub Actions (workflow env).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXPORT_DIR = PROJECT_ROOT / "exports"


def _read_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass
class Settings:
    host: str
    port: int
    user: str
    password: str
    database: str


def load_settings() -> Settings:
    file_values = _read_env_file(PROJECT_ROOT / ".env")

    def get(key: str, default: str) -> str:
        return os.environ.get(key, file_values.get(key, default))

    return Settings(
        host=get("DB_HOST", "127.0.0.1"),
        port=int(get("DB_PORT", "3306")),
        user=get("DB_USER", "root"),
        password=get("DB_PASSWORD", ""),
        database=get("DB_NAME", "precision_sourcing"),
    )


settings = load_settings()
