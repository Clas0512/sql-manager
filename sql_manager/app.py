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
from sql_manager.db.auth import AuthManager
from sql_manager.db.connection import ConnectionManager
from sql_manager.db.executor import QueryExecutor
from sql_manager.db.inspector import SchemaInspector
from sql_manager.db.seed import DatabaseSeeder
from sql_manager.db.version_control import VersionControlManager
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
        self.auth = AuthManager()  # uses its own auth.db
        self.display = DisplayManager()
        self.query_store = QueryStore()
        self.suggestions = SuggestionEngine(self.inspector)
        self.prompts = PromptManager()
        self.menu = MenuManager()
        # Version control (commits & branches) — persists to data/vcs.json
        vcs_path = str(Path(db_path).parent / "vcs.json")
        self.vcs = VersionControlManager(persistence_path=vcs_path)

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
        "users":   "_handle_user_management",
        "seed":    "_handle_seed_database",
        "vcs":     "_handle_version_control",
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
            self._record_commit(query, result.rowcount)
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
            self._record_commit(query, result.rowcount)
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
            self._record_commit(query, result.rowcount)
            self.display.show_success(
                f"Deleted {result.rowcount} row(s) from {table}."
            )
        except Exception as exc:
            self.display.show_error(str(exc))

    # 9 ── User Management ──────────────────────────────────────────────────────

    _USER_ACTIONS = {
        "list":        "_user_list",
        "create":      "_user_create",
        "change_pw":   "_user_change_password",
        "reset_pw":    "_user_reset_password",
        "change_role": "_user_change_role",
        "unlock":      "_user_unlock",
        "lock":        "_user_lock",
        "delete_acct": "_user_delete",
        "test_login":  "_user_test_login",
    }

    def _handle_user_management(self) -> None:
        while True:
            action = self.menu.show_user_management_menu()
            if action is None:
                return

            handler_name = self._USER_ACTIONS.get(action)
            if handler_name:
                try:
                    getattr(self, handler_name)()
                except Exception as exc:
                    self.display.show_error(str(exc))

    # ── sub-handlers ──────────────────────────────────────────────────────

    def _user_list(self) -> None:
        accounts = self.auth.list_accounts()
        self.display.show_accounts_table(accounts)

    def _user_create(self) -> None:
        username = self.prompts.get_username_input("New username:")
        if not username:
            return

        if self.auth.get_account(username):
            self.display.show_error(
                f"Account '{username}' already exists."
            )
            return

        password = self.prompts.get_password_input("Password:")
        if not password:
            return

        confirm_pw = self.prompts.get_password_input("Confirm password:")
        if confirm_pw != password:
            self.display.show_error("Passwords do not match.")
            return

        role = self.menu.select_role()
        if not role:
            return

        self.auth.create_account(username, password, role)
        self.display.show_success(
            f"Account '{username}' created with role '{role}'."
        )

    def _user_change_password(self) -> None:
        accounts = self.auth.list_accounts()
        if not accounts:
            self.display.show_info("No accounts found.")
            return

        username = self.menu.select_account(accounts)
        if not username:
            return

        old_pw = self.prompts.get_password_input("Current password:")
        if not old_pw:
            return

        new_pw = self.prompts.get_password_input("New password:")
        if not new_pw:
            return

        confirm_pw = self.prompts.get_password_input("Confirm new password:")
        if confirm_pw != new_pw:
            self.display.show_error("Passwords do not match.")
            return

        result = self.auth.change_password(username, old_pw, new_pw)
        if result["success"]:
            self.display.show_success(result["message"])
        else:
            self.display.show_error(result["message"])

    def _user_reset_password(self) -> None:
        accounts = self.auth.list_accounts()
        if not accounts:
            self.display.show_info("No accounts found.")
            return

        username = self.menu.select_account(accounts)
        if not username:
            return

        new_pw = self.prompts.get_password_input("New password:")
        if not new_pw:
            return

        confirm_pw = self.prompts.get_password_input("Confirm new password:")
        if confirm_pw != new_pw:
            self.display.show_error("Passwords do not match.")
            return

        if self.auth.reset_password(username, new_pw):
            self.display.show_success(
                f"Password reset for '{username}'. Account unlocked."
            )
        else:
            self.display.show_error(f"Account '{username}' not found.")

    def _user_change_role(self) -> None:
        accounts = self.auth.list_accounts()
        if not accounts:
            self.display.show_info("No accounts found.")
            return

        username = self.menu.select_account(accounts)
        if not username:
            return

        new_role = self.menu.select_role()
        if not new_role:
            return

        if self.auth.change_role(username, new_role):
            self.display.show_success(
                f"Role for '{username}' changed to '{new_role}'."
            )
        else:
            self.display.show_error(f"Account '{username}' not found.")

    def _user_unlock(self) -> None:
        accounts = self.auth.list_accounts()
        locked = [a for a in accounts if a["is_locked"]]
        if not locked:
            self.display.show_info("No locked accounts.")
            return

        username = self.menu.select_account(locked)
        if not username:
            return

        if self.auth.unlock_account(username):
            self.display.show_success(f"Account '{username}' unlocked.")
        else:
            self.display.show_error(f"Account '{username}' not found.")

    def _user_lock(self) -> None:
        accounts = self.auth.list_accounts()
        unlocked = [a for a in accounts if not a["is_locked"]]
        if not unlocked:
            self.display.show_info("No unlocked accounts to lock.")
            return

        username = self.menu.select_account(unlocked)
        if not username:
            return

        if not self.menu.confirm(
            f"Lock account '{username}'?", default=False
        ):
            return

        if self.auth.lock_account(username):
            self.display.show_success(f"Account '{username}' locked.")
        else:
            self.display.show_error(f"Account '{username}' not found.")

    def _user_delete(self) -> None:
        accounts = self.auth.list_accounts()
        if not accounts:
            self.display.show_info("No accounts found.")
            return

        username = self.menu.select_account(accounts)
        if not username:
            return

        if not self.menu.confirm(
            f"Permanently delete account '{username}'?", default=False
        ):
            return

        if self.auth.delete_account(username):
            self.display.show_success(f"Account '{username}' deleted.")
        else:
            self.display.show_error(f"Account '{username}' not found.")

    def _user_test_login(self) -> None:
        username = self.prompts.get_username_input("Username:")
        if not username:
            return

        password = self.prompts.get_password_input("Password:")
        if not password:
            return

        result = self.auth.authenticate(username, password)
        if result["success"]:
            self.display.show_success(result["message"])
            self.display.show_account_detail(result["account"])
        else:
            self.display.show_error(result["message"])

    # 10 ── Seed / Reset Database ──────────────────────────────────────────────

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

    # 11 ── Version Control (Commits & Branches) ───────────────────────────────

    def _handle_version_control(self) -> None:
        """Display version control view: branches and commit history."""
        while True:
            viz = self.vcs.visualize()
            self.display.show_version_control(
                branches=viz["branches"],
                commits=viz["commits"],
                current_branch=viz["current_branch"],
            )

            action = self.menu.show_version_control_menu()
            if action is None or action == "back":
                return

            if action == "create_branch":
                name = self.prompts.get_value_input("New branch name:")
                if name:
                    try:
                        self.vcs.create_branch(name)
                        self.display.show_success(f"Branch '{name}' created.")
                    except ValueError as e:
                        self.display.show_error(str(e))

            elif action == "switch_branch":
                branches = [b["name"] for b in viz["branches"]]
                # Simple text select via questionary
                import questionary
                from sql_manager.ui.menu import CUSTOM_STYLE
                choice = questionary.select(
                    "Select branch:",
                    choices=branches,
                    style=CUSTOM_STYLE,
                ).ask()
                if choice:
                    self.vcs.switch_branch(choice)
                    self.display.show_success(f"Switched to branch '{choice}'.")

            elif action == "delete_branch":
                import questionary
                from sql_manager.ui.menu import CUSTOM_STYLE
                branches = [b["name"] for b in viz["branches"] if b["name"] != "main"]
                if not branches:
                    self.display.show_info("No non-main branches to delete.")
                    continue
                choice = questionary.select(
                    "Delete branch:",
                    choices=branches + ["← Cancel"],
                    style=CUSTOM_STYLE,
                ).ask()
                if choice and choice != "← Cancel":
                    if self.menu.confirm(f"Delete branch '{choice}'?", default=False):
                        self.vcs.delete_branch(choice)
                        self.display.show_success(f"Branch '{choice}' deleted.")

            elif action == "view_commit":
                if not viz["commits"]:
                    self.display.show_info("No commits to view.")
                    continue
                import questionary
                from sql_manager.ui.menu import CUSTOM_STYLE
                ids = [c["id"] for c in viz["commits"]]
                choice = questionary.select(
                    "Select commit:",
                    choices=ids + ["← Cancel"],
                    style=CUSTOM_STYLE,
                ).ask()
                if choice and choice != "← Cancel":
                    commit = self.vcs.get_commit(choice)
                    if commit:
                        self.display.show_commit_detail({
                            "id": commit.short_id,
                            "branch": commit.branch,
                            "author": commit.author,
                            "time": commit.formatted_time,
                            "message": commit.message,
                            "rowcount": commit.rowcount,
                            "query_preview": commit.query,
                        })

    # 12 ── Exit ───────────────────────────────────────────────────────────────

    def _handle_exit(self) -> None:
        self.connection.close()
        self.auth.close()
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
            # Record as a commit in version control
            self._record_commit(query, result.rowcount)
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

    def _record_commit(self, query: str, rowcount: int) -> None:
        """Record a query execution as a commit in version control."""
        try:
            # Generate a short message from query
            first_word = query.strip().split()[0].upper() if query.strip() else "QUERY"
            msg = f"{first_word} operation"
            self.vcs.commit(
                message=msg,
                query=query,
                rowcount=rowcount,
                author=self._get_current_user(),
            )
        except Exception:
            # Non-fatal: version control should never break main flow
            pass

    def _get_current_user(self) -> str:
        """Return current user for commit author (best-effort)."""
        # Try to get from auth if a user is "logged in" conceptually
        # For now, default to "user"
        return "user"
