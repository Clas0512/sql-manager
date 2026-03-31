"""
Schema inspector.

Reads SQLite metadata (tables, columns, foreign keys, indexes) so
that other modules can build menus and auto-complete suggestions
without hard-coding any schema knowledge.
"""

from typing import Any, Dict, List, Optional

from sql_manager.db.connection import ConnectionManager


class SchemaInspector:
    """Introspects the live database schema via PRAGMA statements."""

    def __init__(self, connection: ConnectionManager) -> None:
        self.connection = connection

    # ── tables ────────────────────────────────────────────────────────────────

    def get_tables(self) -> List[str]:
        """Return a sorted list of user table names."""
        with self.connection.cursor() as cur:
            cur.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            )
            return [row[0] for row in cur.fetchall()]

    # ── columns ───────────────────────────────────────────────────────────────

    def get_columns(self, table: str) -> List[Dict[str, Any]]:
        """Return column metadata for *table*."""
        with self.connection.cursor() as cur:
            cur.execute(f"PRAGMA table_info('{table}')")
            return [
                {
                    "id": row[0],
                    "name": row[1],
                    "type": row[2],
                    "not_null": bool(row[3]),
                    "default": row[4],
                    "primary_key": bool(row[5]),
                }
                for row in cur.fetchall()
            ]

    # ── primary key ───────────────────────────────────────────────────────────

    def get_primary_key(self, table: str) -> str:
        """Return the primary-key column name (falls back to ``rowid``)."""
        for col in self.get_columns(table):
            if col["primary_key"]:
                return col["name"]
        return "rowid"

    # ── foreign keys ──────────────────────────────────────────────────────────

    def get_foreign_keys(self, table: str) -> List[Dict[str, str]]:
        """Return foreign-key relationships originating from *table*."""
        with self.connection.cursor() as cur:
            cur.execute(f"PRAGMA foreign_key_list('{table}')")
            return [
                {"from": row[3], "table": row[2], "to": row[4]}
                for row in cur.fetchall()
            ]

    # ── indexes ───────────────────────────────────────────────────────────────

    def get_indexes(self, table: str) -> List[Dict[str, Any]]:
        """Return index information for *table*."""
        with self.connection.cursor() as cur:
            cur.execute(f"PRAGMA index_list('{table}')")
            indexes: List[Dict[str, Any]] = []
            for row in cur.fetchall():
                cur.execute(f"PRAGMA index_info('{row[1]}')")
                columns = [col[2] for col in cur.fetchall()]
                indexes.append(
                    {"name": row[1], "unique": bool(row[2]), "columns": columns}
                )
            return indexes

    # ── row count ─────────────────────────────────────────────────────────────

    def get_row_count(self, table: str) -> int:
        """Return the number of rows in *table*."""
        with self.connection.cursor() as cur:
            cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            return cur.fetchone()[0]

    # ── convenience ───────────────────────────────────────────────────────────

    def get_all_column_names(self) -> Dict[str, List[str]]:
        """Return ``{table: [col, …]}`` for every user table."""
        return {
            table: [c["name"] for c in self.get_columns(table)]
            for table in self.get_tables()
        }

    def is_auto_increment(self, column: Dict[str, Any]) -> bool:
        """Heuristic: INTEGER PRIMARY KEY is auto-increment in SQLite."""
        return column["primary_key"] and column["type"].upper() == "INTEGER"
