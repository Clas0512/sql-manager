"""
Application orchestrator.

Ties every subsystem together into a single event loop that responds
to menu selections.  Each ``_handle_*`` method encapsulates one
top-level feature and delegates to the appropriate service classes.
"""

import sys
from pathlib import Path
from typing import Optional

from sql_manager.config import DEFAULT_DB_PATH, PAGE_SIZE
from sql_manager.db.connection import ConnectionManager
from sql_manager.db.executor import QueryExecutor
from sql_manager.db.inspector import SchemaInspector
from sql_manager.db.seed import DatabaseSeeder
from sql_manager.queries.store import QueryStore
from sql_manager.queries.suggestions import SuggestionEngine
from sql_manager.ui.display import DisplayManager
from sql_manager.ui.menu import MenuManager
from sql_manager.ui.prompts import PromptManager


class Application:
    """Top-level controller for the SQL Manager CLI."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        self._ensure_data_dir()

        # ── services ──────────────────────────────────────────────────────
        self.connection = ConnectionManager(db_path)
        self.inspector = SchemaInspector(self.connection)
        self.executor = QueryExecutor(self.connection)
        self.seeder = DatabaseSeeder(self.connection)
        self.display = DisplayManager()
        self.query_store = QueryStore()
        self.suggestions = SuggestionEngine(self.inspector)
        self.prompts = PromptManager()
        self.menu = MenuManager()

    # ── bootstrap ─────────────────────────────────────────────────────────────

    def _ensure_data_dir(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def run(self) -> None:
        """Show the banner and enter the main loop."""
        self.display.show_banner()

        if not Path(self.db_path).exists() or not self.inspector.get_tables():
            self.display.show_info(
                "No database found — seeding with sample data …"
            )
            self.seeder.seed()
            self.display.show_success("Sample database created!")

        self._main_loop()

    # ── main loop ─────────────────────────────────────────────────────────────

    _ACTIONS = {
        "browse":  "_handle_browse_tables",
        "execute": "_handle_execute_query",
        "stored":  "_handle_stored_queries",
        "suggest": "_handle_suggestions",
        "schema":  "_handle_schema_inspector",
        "insert":  "_handle_insert_record",
        "update":  "_handle_update_record",
        "delete":  "_handle_delete_record",
        "seed":    "_handle_seed_database",
        "exit":    "_handle_exit",
    }

    def _main_loop(self) -> None:
        while True:
            try:
                choice = self.menu.show_main_menu()
                if choice is None:          # Ctrl-C / Escape
                    self._handle_exit()

                handler_name = self._ACTIONS.get(choice)
                if handler_name:
                    getattr(self, handler_name)()
            except KeyboardInterrupt:
                self._handle_exit()
            except Exception as exc:
                self.display.show_error(str(exc))

    # ──────────────────────────────────────────────────────────────────────────
    #  Feature handlers
    # ──────────────────────────────────────────────────────────────────────────

    # 1 ── Browse Tables ───────────────────────────────────────────────────────

    def _handle_browse_tables(self) -> None:
        tables = self._require_tables()
        if not tables:
            return

        table = self.menu.select_table(tables, self.inspector)
        if not table:
            return

        page = 0
        total = self.inspector.get_row_count(table)
        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

        while True:
            offset = page * PAGE_SIZE
            result = self.executor.execute(
                f'SELECT * FROM "{table}" LIMIT ? OFFSET ?',
                (PAGE_SIZE, offset),
            )
            self.display.show_query_result(
                result.rows,
                result.columns,
                title=(
                    f"📊 {table}  ·  page {page + 1}/{total_pages}"
                    f"  ·  {total} total rows"
                ),
            )

            action = self.menu.select_page_action(page, total_pages)
            if action == "next":
                page += 1
            elif action == "prev":
                page -= 1
            else:
                break

    # 2 ── Execute Custom Query ────────────────────────────────────────────────

    def _handle_execute_query(self) -> None:
        tables = self.inspector.get_tables()
        column_map = self.inspector.get_all_column_names()

        while True:
            self.display.show_info(
                "Type your SQL (Tab → autocomplete, Ctrl-C → cancel):"
            )
            query = self.prompts.get_sql_input(tables, column_map)
            if not query:
                return

            self._run_and_show(query)

            if not self.menu.confirm("Run another query?", default=False):
                return

    # 3 ── Stored Queries ──────────────────────────────────────────────────────

    def _handle_stored_queries(self) -> None:
        names = self.query_store.names
        if not names:
            self.display.show_info("No stored queries available.")
            return

        name = self.menu.select_stored_query(names)
        if not name:
            return

        query = self.query_store.get(name)
        self.display.show_query_preview(query)
        self._run_and_show(query, title=name)

    # 4 ── Query Suggestions ───────────────────────────────────────────────────

    def _handle_suggestions(self) -> None:
        all_suggestions = self.suggestions.get_all_suggestions()
        if not all_suggestions:
            self.display.show_info(
                "No suggestions available. Seed the database first."
            )
            return

        labels = [s["label"] for s in all_suggestions]
        selection = self.menu.select_suggestion(labels)
        if not selection:
            return

        query: Optional[str] = None
        for s in all_suggestions:
            if s["label"] == selection:
                query = s["query"]
                break
        if not query:
            return

        self.display.show_query_preview(query)
        self._run_and_show(query, title=selection)

    # 5 ── Schema Inspector ────────────────────────────────────────────────────

    def _handle_schema_inspector(self) -> None:
        tables = self._require_tables()
        if not tables:
            return

        table = self.menu.select_table(tables, self.inspector)
        if not table:
            return

        self.display.show_schema(
            table,
            columns=self.inspector.get_columns(table),
            foreign_keys=self.inspector.get_foreign_keys(table),
            indexes=self.inspector.get_indexes(table),
            row_count=self.inspector.get_row_count(table),
        )

    # 6 ── Insert Record ───────────────────────────────────────────────────────

    def _handle_insert_record(self) -> None:
        tables = self._require_tables()
        if not tables:
            return

        table = self.menu.select_table(tables, self.inspector)
        if not table:
            return

        columns = self.inspector.get_columns(table)
        values: dict = {}

        for col in columns:
            if self.inspector.is_auto_increment(col):
                continue  # skip auto-generated PK

            hint = f"{col['name']} ({col['type']}"
            if col["not_null"]:
                hint += ", required"
            if col["default"] is not None:
                hint += f", default={col['default']}"
            hint += "):"

            value = self.prompts.get_value_input(hint)
            if value is None:          # cancelled
                return

            if value == "":
                if col["default"] is not None:
                    continue           # rely on DB default
                if not col["not_null"]:
                    values[col["name"]] = None
                    continue
                # required but empty → keep as empty string so DB raises
            values[col["name"]] = value

        if not values:
            return

        cols_sql = ", ".join(f'"{k}"' for k in values)
        placeholders = ", ".join("?" for _ in values)
        query = f'INSERT INTO "{table}" ({cols_sql}) VALUES ({placeholders})'
        params = tuple(values.values())

        self.display.show_query_preview(query)
        self.display.show_info(f"Parameters: {params}")

        if not self.menu.confirm("Execute this INSERT?"):
            return

        try:
            result = self.executor.execute(query, params)
            self.display.show_success(
                f"Inserted {result.rowcount} row(s) into {table}."
            )
        except Exception as exc:
            self.display.show_error(str(exc))

    # 7 ── Update Record ───────────────────────────────────────────────────────

    def _handle_update_record(self) -> None:
        tables = self._require_tables()
        if not tables:
            return

        table = self.menu.select_table(tables, self.inspector)
        if not table:
            return

        # Show existing rows so the user can pick an ID
        result = self.executor.execute(f'SELECT * FROM "{table}" LIMIT 50')
        if not result.rows:
            self.display.show_info(f"Table '{table}' is empty.")
            return
        self.display.show_query_result(
            result.rows, result.columns, title=f"{table} — current rows"
        )

        pk = self.inspector.get_primary_key(table)
        record_id = self.prompts.get_value_input(
            f"Enter {pk} of the record to update:"
        )
        if not record_id:
            return

        # Fetch the target row
        target = self.executor.execute(
            f'SELECT * FROM "{table}" WHERE "{pk}" = ?', (record_id,)
        )
        if not target.rows:
            self.display.show_error(
                f"No record with {pk} = {record_id} in {table}."
            )
            return

        record = target.rows[0]
        self.display.show_query_result(
            target.rows, target.columns, title="Record to update"
        )

        # Collect new values
        columns = self.inspector.get_columns(table)
        updates: dict = {}

        for col in columns:
            if self.inspector.is_auto_increment(col):
                continue

            current = record.get(col["name"], "")
            value = self.prompts.get_value_input(
                f"{col['name']} [current: {current}] (Enter to keep):"
            )
            if value is None:
                return
            if value == "":
                continue               # keep existing value
            updates[col["name"]] = value

        if not updates:
            self.display.show_info("No changes made.")
            return

        set_clause = ", ".join(f'"{k}" = ?' for k in updates)
        query = f'UPDATE "{table}" SET {set_clause} WHERE "{pk}" = ?'
        params = tuple(list(updates.values()) + [record_id])

        self.display.show_query_preview(query)
        self.display.show_info(f"Parameters: {params}")

        if not self.menu.confirm("Execute this UPDATE?"):
            return

        try:
            result = self.executor.execute(query, params)
            self.display.show_success(
                f"Updated {result.rowcount} row(s) in {table}."
            )
        except Exception as exc:
            self.display.show_error(str(exc))

    # 8 ── Delete Record ───────────────────────────────────────────────────────

    def _handle_delete_record(self) -> None:
        tables = self._require_tables()
        if not tables:
            return

        table = self.menu.select_table(tables, self.inspector)
        if not table:
            return

        result = self.executor.execute(f'SELECT * FROM "{table}" LIMIT 50')
        if not result.rows:
            self.display.show_info(f"Table '{table}' is empty.")
            return

        self.display.show_query_result(
            result.rows,
            result.columns,
            title=f"{table} — select rows to delete",
        )

        pk = self.inspector.get_primary_key(table)

        # Build a checkbox list from the current rows
        choices = []
        for row in result.rows:
            summary = " │ ".join(
                f"{k}: {v}" for k, v in list(row.items())[:4]
            )
            choices.append({"name": summary, "value": str(row[pk])})

        selected = self.menu.select_records_to_delete(choices)
        if not selected:
            self.display.show_info("No records selected.")
            return

        if not self.menu.confirm(
            f"Delete {len(selected)} record(s) from {table}?", default=False
        ):
            return

        placeholders = ", ".join("?" for _ in selected)
        query = f'DELETE FROM "{table}" WHERE "{pk}" IN ({placeholders})'

        try:
            result = self.executor.execute(query, tuple(selected))
            self.display.show_success(
                f"Deleted {result.rowcount} row(s) from {table}."
            )
        except Exception as exc:
            self.display.show_error(str(exc))

    # 9 ── Seed / Reset Database ───────────────────────────────────────────────

    def _handle_seed_database(self) -> None:
        existing = self.inspector.get_tables()
        if existing:
            self.display.show_warning(
                "Re-seeding will DROP all tables and recreate them "
                "with sample data."
            )
            if not self.menu.confirm("Continue?", default=False):
                return
            self.seeder.reset()
        else:
            self.seeder.seed()

        self.display.show_success(
            "Database seeded with sample data (5 tables, 36 rows)!"
        )

    # 10 ── Exit ───────────────────────────────────────────────────────────────

    def _handle_exit(self) -> None:
        self.connection.close()
        self.display.show_info("Goodbye! 👋")
        sys.exit(0)

    # ── shared helpers ────────────────────────────────────────────────────────

    def _require_tables(self):
        """Return the table list or show a hint and return ``None``."""
        tables = self.inspector.get_tables()
        if not tables:
            self.display.show_info(
                "No tables found. Use 🌱 Seed Database first."
            )
            return None
        return tables

    def _run_and_show(self, query: str, title: str = "Query Results") -> None:
        """Execute *query* and display results or an error."""
        try:
            result = self.executor.execute(query)
            if result.has_results:
                self.display.show_query_result(
                    result.rows, result.columns, title=title
                )
            else:
                self.display.show_success(
                    f"Query executed — {result.rowcount} row(s) affected."
                )
        except Exception as exc:
            self.display.show_error(str(exc))
