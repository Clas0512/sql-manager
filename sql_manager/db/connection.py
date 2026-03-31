"""
Database connection manager.

Provides a single long-lived connection with a transactional cursor
context-manager that automatically commits on success and rolls back
on failure.
"""

import sqlite3
from contextlib import contextmanager
from typing import Optional, Generator


class ConnectionManager:
    """Manages a single SQLite connection and exposes a transactional cursor."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._connection: Optional[sqlite3.Connection] = None

    # ── connection property ───────────────────────────────────────────────────

    @property
    def connection(self) -> sqlite3.Connection:
        """Return the existing connection or create a new one."""
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.execute("PRAGMA foreign_keys = ON")
        return self._connection

    # ── transactional cursor ──────────────────────────────────────────────────

    @contextmanager
    def cursor(self) -> Generator[sqlite3.Cursor, None, None]:
        """Yield a cursor that commits on clean exit and rolls back on error."""
        cur = self.connection.cursor()
        try:
            yield cur
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cur.close()

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def close(self) -> None:
        """Close the underlying connection if open."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None
