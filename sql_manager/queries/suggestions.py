"""
Context-aware query suggestion engine.

Inspects the live schema to generate three families of suggestions:

1. **Table browsing** — simple SELECT for each table.
2. **JOIN suggestions** — one per foreign-key relationship.
3. **Aggregate suggestions** — COUNT/MIN/MAX/AVG for numeric columns.
"""

from typing import Any, Dict, List

from sql_manager.db.inspector import SchemaInspector


class SuggestionEngine:
    """Generates executable SQL suggestions from the current schema."""

    def __init__(self, inspector: SchemaInspector) -> None:
        self.inspector = inspector

    # ── public API ────────────────────────────────────────────────────────────

    def get_all_suggestions(self) -> List[Dict[str, str]]:
        """Return every suggestion grouped as browse → join → aggregate."""
        suggestions: List[Dict[str, str]] = []
        suggestions.extend(self.get_table_suggestions())
        suggestions.extend(self.get_join_suggestions())
        suggestions.extend(self.get_aggregate_suggestions())
        return suggestions

    # ── browse suggestions ────────────────────────────────────────────────────

    def get_table_suggestions(self) -> List[Dict[str, str]]:
        """One SELECT * per table."""
        results: List[Dict[str, str]] = []
        for table in self.inspector.get_tables():
            count = self.inspector.get_row_count(table)
            results.append(
                {
                    "label": f"📋 Browse {table} ({count} rows)",
                    "query": f'SELECT * FROM "{table}" LIMIT 50',
                }
            )
        return results

    # ── join suggestions ──────────────────────────────────────────────────────

    def get_join_suggestions(self) -> List[Dict[str, str]]:
        """One JOIN per foreign-key relationship."""
        results: List[Dict[str, str]] = []
        for table in self.inspector.get_tables():
            for fk in self.inspector.get_foreign_keys(table):
                ref = fk["table"]
                results.append(
                    {
                        "label": (
                            f"🔗 Join {table} ↔ {ref}  "
                            f"({table}.{fk['from']} → {ref}.{fk['to']})"
                        ),
                        "query": (
                            f'SELECT * FROM "{table}" '
                            f'JOIN "{ref}" '
                            f'ON "{table}"."{fk["from"]}" = '
                            f'"{ref}"."{fk["to"]}" '
                            f"LIMIT 50"
                        ),
                    }
                )
        return results

    # ── aggregate suggestions ─────────────────────────────────────────────────

    def get_aggregate_suggestions(self) -> List[Dict[str, str]]:
        """COUNT / MIN / MAX / AVG for every numeric column."""
        results: List[Dict[str, str]] = []
        for table in self.inspector.get_tables():
            numeric_cols = [
                c
                for c in self.inspector.get_columns(table)
                if c["type"].upper() in ("INTEGER", "REAL")
                and not c["primary_key"]
            ]
            for col in numeric_cols:
                name = col["name"]
                results.append(
                    {
                        "label": f"📊 Stats for {table}.{name}",
                        "query": (
                            f"SELECT "
                            f'COUNT(*) AS count, '
                            f'MIN("{name}") AS min, '
                            f'MAX("{name}") AS max, '
                            f'ROUND(AVG("{name}"), 2) AS avg '
                            f'FROM "{table}"'
                        ),
                    }
                )
        return results
