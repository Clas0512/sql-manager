"""
Database connection manager with multi-database support.

Provides a modular, extensible architecture for database connections:
- Abstract base class defines the interface (DB-API 2.0 compatible)
- Concrete implementations for specific databases (SQLite, etc.)
- Factory function to create appropriate connection manager
- Transactional cursor context manager with auto commit/rollback

This design enables easy addition of new database backends (PostgreSQL,
MySQL, etc.) without modifying application code.
"""

from __future__ import annotations

import abc
from contextlib import contextmanager
from typing import Any, Generator, Optional, TypeVar

# Type variable for concrete cursor types (implementation-specific)
CursorT = TypeVar("CursorT")
ConnectionT = TypeVar("ConnectionT")


# ═══════════════════════════════════════════════════════════════════════════════
#  Abstract Base Class — Database Connection Interface
# ═══════════════════════════════════════════════════════════════════════════════


class BaseConnectionManager(abc.ABC):
    """
    Abstract base class for database connection managers.

    Defines the interface all database backends must implement.
    Follows DB-API 2.0 (PEP 249) patterns for maximum compatibility.

    Subclasses must implement:
        - connection (property): Return raw connection object
        - cursor (context manager): Yield a transactional cursor
        - close(): Cleanly close the connection
        - _create_connection(): Internal connection creation logic
    """

    # ── Public Interface ──────────────────────────────────────────────────────

    @property
    @abc.abstractmethod
    def connection(self) -> Any:
        """
        Return the active connection, creating one if needed.

        Returns:
            The underlying database connection object (type varies by backend).
        """
        raise NotImplementedError

    @contextmanager
    @abc.abstractmethod
    def cursor(self) -> Generator[Any, None, None]:
        """
        Context manager yielding a transactional cursor.

        On successful exit: commits the transaction.
        On exception: rolls back the transaction.
        Always closes the cursor on exit.

        Yields:
            A cursor object for executing SQL statements.
        """
        raise NotImplementedError  # pragma: no cover

    @abc.abstractmethod
    def close(self) -> None:
        """Close the underlying connection and release resources."""
        raise NotImplementedError

    # ── Optional Hooks (override in subclasses if needed) ────────────────────

    def execute(self, query: str, params: tuple = ()) -> Any:
        """
        Convenience method: execute a single statement with auto-transaction.

        Subclasses may override for backend-specific optimizations.
        """
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur

    def executemany(self, query: str, seq_of_params: list) -> Any:
        """
        Convenience method: execute many statements with auto-transaction.

        Subclasses may override for backend-specific optimizations.
        """
        with self.cursor() as cur:
            cur.executemany(query, seq_of_params)
            return cur

    def fetchall(self, query: str, params: tuple = ()) -> list:
        """Execute query and return all rows as list of tuples."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()

    def fetchone(self, query: str, params: tuple = ()) -> Optional[tuple]:
        """Execute query and return a single row or None."""
        with self.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone()


# ═══════════════════════════════════════════════════════════════════════════════
#  SQLite Implementation
# ═══════════════════════════════════════════════════════════════════════════════

import sqlite3


class SQLiteConnectionManager(BaseConnectionManager):
    """
    Connection manager for SQLite databases.

    Features:
        - Lazy connection creation (on first use)
        - Foreign key enforcement via PRAGMA
        - Transactional cursor with automatic commit/rollback
        - Thread-safe by default (check_same_thread=False optional)

    Attributes:
        db_path: Filesystem path to the SQLite database file.
    """

    def __init__(self, db_path: str) -> None:
        """
        Initialize the SQLite connection manager.

        Args:
            db_path: Path to the SQLite database file. Created if missing.
        """
        self.db_path = db_path
        self._connection: Optional[sqlite3.Connection] = None

    # ── Connection Property ───────────────────────────────────────────────────

    @property
    def connection(self) -> sqlite3.Connection:
        """
        Return the active SQLite connection, creating one lazily.

        On first access:
            - Opens the database file
            - Enables foreign key enforcement (PRAGMA foreign_keys=ON)

        Returns:
            sqlite3.Connection: The underlying connection object.
        """
        if self._connection is None:
            self._connection = self._create_connection()
        return self._connection

    def _create_connection(self) -> sqlite3.Connection:
        """
        Create and configure a new SQLite connection.

        Override point for subclasses that need custom connection params
        (e.g., timeout, isolation_level, custom factories).

        Returns:
            A configured sqlite3.Connection instance.
        """
        conn = sqlite3.connect(self.db_path)
        # Enable foreign key constraints (off by default in SQLite)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # ── Transactional Cursor ──────────────────────────────────────────────────

    @contextmanager
    def cursor(self) -> Generator[sqlite3.Cursor, None, None]:
        """
        Yield a cursor with automatic transaction management.

        Behavior:
            - On normal exit: commits pending changes
            - On exception: rolls back to last savepoint
            - Always closes the cursor in finally block

        Yields:
            sqlite3.Cursor: A cursor for executing SQL statements.
        """
        cur = self.connection.cursor()
        try:
            yield cur
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cur.close()

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def close(self) -> None:
        """Close the SQLite connection if open and reset internal state."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None


# ═══════════════════════════════════════════════════════════════════════════════
#  PostgreSQL Implementation
# ═══════════════════════════════════════════════════════════════════════════════


class PostgresConnectionManager(BaseConnectionManager):
    """
    Connection manager for PostgreSQL databases.

    Requires the ``psycopg2`` (or ``psycopg``) package.
    Install with: pip install psycopg2-binary

    Features:
        - Lazy connection creation
        - Transactional cursor with automatic commit/rollback
        - Connection pooling ready (pass pool or connection string)

    Args (via __init__ or factory):
        host: Database host (default "localhost").
        port: Database port (default 5432).
        dbname: Database name.
        user: Username.
        password: Password.
        **kwargs: Extra psycopg2.connect() kwargs (e.g., sslmode).
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        dbname: str = "",
        user: str = "",
        password: str = "",
        **kwargs: Any,
    ) -> None:
        self.host = host
        self.port = port
        self.dbname = dbname
        self.user = user
        self.password = password
        self._extra_kwargs = kwargs
        self._connection: Any = None

    @property
    def connection(self) -> Any:
        """Return the active PostgreSQL connection, creating one lazily."""
        if self._connection is None:
            self._connection = self._create_connection()
        return self._connection

    def _create_connection(self) -> Any:
        """Create a psycopg2 connection."""
        try:
            import psycopg2  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "PostgreSQL support requires 'psycopg2'. "
                "Install it with: pip install psycopg2-binary"
            ) from exc

        return psycopg2.connect(
            host=self.host,
            port=self.port,
            dbname=self.dbname,
            user=self.user,
            password=self.password,
            **self._extra_kwargs,
        )

    @contextmanager
    def cursor(self) -> Generator[Any, None, None]:
        """Yield a psycopg2 cursor with auto commit/rollback."""
        cur = self.connection.cursor()
        try:
            yield cur
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cur.close()

    def close(self) -> None:
        """Close the PostgreSQL connection if open."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None


# ═══════════════════════════════════════════════════════════════════════════════
#  MySQL Implementation
# ═══════════════════════════════════════════════════════════════════════════════


class MySQLConnectionManager(BaseConnectionManager):
    """
    Connection manager for MySQL / MariaDB databases.

    Requires the ``mysql-connector-python`` or ``PyMySQL`` package.
    Install with: pip install mysql-connector-python

    Features:
        - Lazy connection creation
        - Transactional cursor with automatic commit/rollback

    Args (via __init__ or factory):
        host: Database host (default "localhost").
        port: Database port (default 3306).
        database: Database/schema name.
        user: Username.
        password: Password.
        **kwargs: Extra mysql.connector.connect() kwargs.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 3306,
        database: str = "",
        user: str = "",
        password: str = "",
        **kwargs: Any,
    ) -> None:
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self._extra_kwargs = kwargs
        self._connection: Any = None

    @property
    def connection(self) -> Any:
        """Return the active MySQL connection, creating one lazily."""
        if self._connection is None:
            self._connection = self._create_connection()
        return self._connection

    def _create_connection(self) -> Any:
        """Create a MySQL connection using mysql.connector."""
        try:
            import mysql.connector  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "MySQL support requires 'mysql-connector-python'. "
                "Install it with: pip install mysql-connector-python"
            ) from exc

        return mysql.connector.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password,
            **self._extra_kwargs,
        )

    @contextmanager
    def cursor(self) -> Generator[Any, None, None]:
        """Yield a MySQL cursor with auto commit/rollback."""
        cur = self.connection.cursor()
        try:
            yield cur
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cur.close()

    def close(self) -> None:
        """Close the MySQL connection if open."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None


# ═══════════════════════════════════════════════════════════════════════════════
#  Connection Factory
# ═══════════════════════════════════════════════════════════════════════════════


def create_connection_manager(
    db_type: str = "sqlite",
    db_path: str = "",
    **kwargs: Any,
) -> BaseConnectionManager:
    """
    Factory function to create an appropriate connection manager.

    Args:
        db_type: Database backend identifier. Supported:
            - "sqlite" (default): SQLite file database
            - "postgres" / "postgresql": PostgreSQL (requires psycopg2)
            - "mysql" / "mariadb": MySQL / MariaDB (requires mysql-connector-python)
        db_path: Path to the database file (required for sqlite).
        **kwargs: Additional backend-specific arguments:
            For sqlite:   db_path (str)
            For postgres: host, port, dbname, user, password, ...
            For mysql:    host, port, database, user, password, ...

    Returns:
        BaseConnectionManager: A concrete connection manager instance.

    Raises:
        ValueError: If an unsupported db_type is requested.
        ImportError: If the required driver package is not installed.

    Examples:
        >>> # SQLite
        >>> cm = create_connection_manager("sqlite", db_path="data/app.db")

        >>> # PostgreSQL
        >>> cm = create_connection_manager("postgres",
        ...     host="localhost", port=5432, dbname="mydb",
        ...     user="admin", password="secret")

        >>> # MySQL
        >>> cm = create_connection_manager("mysql",
        ...     host="localhost", port=3306, database="mydb",
        ...     user="root", password="rootpass")

        >>> # Use the cursor
        >>> with cm.cursor() as cur:
        ...     cur.execute("SELECT 1")
    """
    db_type = db_type.lower().strip()

    if db_type in ("sqlite", "sqlite3"):
        if not db_path:
            raise ValueError("db_path is required for SQLite connections")
        return SQLiteConnectionManager(db_path)

    if db_type in ("postgres", "postgresql"):
        return PostgresConnectionManager(**kwargs)

    if db_type in ("mysql", "mariadb"):
        return MySQLConnectionManager(**kwargs)

    raise ValueError(
        f"Unsupported database type: '{db_type}'. "
        "Supported: sqlite, postgres, mysql. "
        "Add a new ConnectionManager subclass and register it here."
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  Backwards Compatibility Alias
# ═══════════════════════════════════════════════════════════════════════════════

# Preserve the old class name for existing code that imports it directly
ConnectionManager = SQLiteConnectionManager  # type: ignore[misc,assignment]
