"""
Query executor.

Runs arbitrary SQL against the database and returns a uniform
``QueryResult`` regardless of whether the statement was a SELECT
or a DML write.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from sql_manager.db.connection import ConnectionManager
from sql_manager.config import MAX_QUERY_HISTORY


@dataclass
class QueryResult:
    """Container for query execution results."""

    rows: List[Dict[str, Any]] = field(default_factory=list)
    columns: List[str] = field(default_factory=list)
    rowcount: int = 0
    has_results: bool = False


class QueryExecutor:
    """Executes SQL statements and tracks query history."""

    def __init__(self, connection: ConnectionManager) -> None:
        self.connection = connection
        self.history: List[str] = []

    # ── public API ────────────────────────────────────────────────────────────

    def execute(
        self, query: str, params: Tuple[Any, ...] = ()
    ) -> QueryResult:
        """Execute *query* and return a :class:`QueryResult`.

        Works for both read (SELECT) and write (INSERT / UPDATE / DELETE)
        statements.
        """
        self._record(query)

        with self.connection.cursor() as cur:
            cur.execute(query, params)

            if cur.description:                           # SELECT-like
                columns = [desc[0] for desc in cur.description]
                rows = [
                    dict(zip(columns, row)) for row in cur.fetchall()
                ]
                return QueryResult(
                    rows=rows,
                    columns=columns,
                    rowcount=len(rows),
                    has_results=True,
                )

            return QueryResult(rowcount=cur.rowcount)      # DML

    # ── internals ─────────────────────────────────────────────────────────────

    def _record(self, query: str) -> None:
        """Append *query* to the history ring-buffer."""
        self.history.append(query)
        if len(self.history) > MAX_QUERY_HISTORY:
            self.history = self.history[-MAX_QUERY_HISTORY:]
