"""
Tools the agent can call.

The only tool here is `query_data`, which runs a read-only SQL query against the
programs dataset. The CSV is loaded into an in-memory SQLite database so you can
use plain SQL (the same skill you'd use against PostgreSQL in production).

The database plumbing (`load_programs_db`) is done for you. Your job is to make
`query_data` safe and robust.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import List

DATA_PATH = Path(__file__).resolve().parent / "data" / "programs.csv"

COLUMNS = [
    ("program_id", "TEXT"),
    ("program_name", "TEXT"),
    ("region", "TEXT"),
    ("sector", "TEXT"),
    ("year", "INTEGER"),
    ("budget_usd", "INTEGER"),
    ("people_served", "INTEGER"),
    ("status", "TEXT"),
]


def load_programs_db(csv_path: Path = DATA_PATH) -> sqlite3.Connection:
    """Load the CSV into a fresh in-memory SQLite DB and return the connection."""
    con = sqlite3.connect(":memory:")
    col_defs = ", ".join(f"{name} {sqltype}" for name, sqltype in COLUMNS)
    con.execute(f"CREATE TABLE programs ({col_defs})")

    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        names = [c[0] for c in COLUMNS]
        placeholders = ", ".join("?" for _ in names)

        con.executemany(
            f"INSERT INTO programs VALUES ({placeholders})",
            [tuple(row[n] for n in names) for row in reader],
        )

    return con


FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
    "REPLACE",
    "TRUNCATE",
}


def _validate_sql(sql: str) -> str:
    """
    Validate that the SQL is a single read-only SELECT statement.
    Returns the cleaned SQL.
    Raises ValueError if invalid.
    """

    if not isinstance(sql, str):
        raise ValueError("SQL must be a string.")

    sql = sql.strip()

    if not sql:
        raise ValueError("SQL cannot be empty.")

    upper = sql.upper()

    # Must begin with SELECT
    if not upper.startswith("SELECT"):
        raise ValueError("Only SELECT statements are allowed.")

    # Prevent multiple statements.
    # Allow a single optional trailing semicolon.
    body = sql[:-1] if sql.endswith(";") else sql

    if ";" in body:
        raise ValueError("Multiple SQL statements are not allowed.")

    # Remove trailing semicolon
    sql = body
    upper = sql.upper()

    for keyword in FORBIDDEN_KEYWORDS:
        if keyword in upper:
            raise ValueError(f"{keyword} statements are not allowed.")

    return sql


def query_data(sql: str, con: sqlite3.Connection | None = None) -> List[list]:
    """
    Run a read-only SQL query against the `programs` table.

    Args:
        sql: SQL SELECT statement.
        con: Optional existing SQLite connection.

    Returns:
        List of rows, where each row is a list.

    Raises:
        ValueError:
            Invalid SQL or forbidden statement.

        RuntimeError:
            SQL execution failed.
    """

    sql = _validate_sql(sql)

    own_connection = False

    if con is None:
        con = load_programs_db()
        own_connection = True

    try:
        cursor = con.execute(sql)
        rows = cursor.fetchall()
        return [list(row) for row in rows]

    except sqlite3.Error as e:
        raise RuntimeError(f"SQL execution failed: {e}") from e

    finally:
        if own_connection:
            con.close()