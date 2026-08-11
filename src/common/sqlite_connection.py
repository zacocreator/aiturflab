from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


DEFAULT_SQLITE_PATH = Path(r"E:\jravan\jravan_mvp_2016_2024_race_difn.db")


def resolve_sqlite_path(db_path: str | Path | None = None) -> Path:
    path = Path(db_path) if db_path is not None else DEFAULT_SQLITE_PATH
    if not path.exists():
        raise FileNotFoundError(f"SQLite database not found: {path}")
    return path


@contextmanager
def sqlite_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(resolve_sqlite_path(db_path), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 30000")
    try:
        yield connection
    finally:
        connection.close()
