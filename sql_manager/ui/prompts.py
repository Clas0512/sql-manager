"""
Input prompts with auto-completion.

Uses *prompt_toolkit* directly (the engine behind questionary) so we
can provide SQL keyword + schema-aware completions and persistent
query history.
"""

from typing import Dict, List, Optional

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.formatted_text import HTML

import questionary
from sql_manager.ui.menu import CUSTOM_STYLE

# ── SQL keywords offered for Tab-completion ───────────────────────────────────

_SQL_KEYWORDS = [
    # DQL
    "SELECT", "FROM", "WHERE", "AND", "OR", "NOT", "IN", "LIKE",
    "BETWEEN", "IS", "NULL", "AS", "DISTINCT", "LIMIT", "OFFSET",
    # Joins
    "JOIN", "LEFT", "RIGHT", "INNER", "OUTER", "CROSS", "ON",
    # Aggregation
    "GROUP", "BY", "ORDER", "ASC", "DESC", "HAVING",
    "COUNT", "SUM", "AVG", "MIN", "MAX", "ROUND",
    # DML
    "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE",
    # DDL
    "CREATE", "TABLE", "DROP", "ALTER", "INDEX",
    "PRIMARY", "KEY", "FOREIGN", "REFERENCES", "AUTOINCREMENT",
    # Control
    "CASE", "WHEN", "THEN", "ELSE", "END",
    "UNION", "ALL", "EXISTS", "CAST", "COALESCE", "IFNULL",
]


class PromptManager:
    """Text-input prompts with SQL auto-complete and history."""

    def __init__(self) -> None:
        self._history = InMemoryHistory()
        self._session: Optional[PromptSession] = None

    # ── SQL input ─────────────────────────────────────────────────────────────

    def get_sql_input(
        self,
        tables: Optional[List[str]] = None,
        column_map: Optional[Dict[str, List[str]]] = None,
    ) -> Optional[str]:
        """Prompt for a SQL statement with Tab-completion.

        Completions include SQL keywords, table names, and column names.
        Mouse support is enabled for cursor placement.
        """
        words = list(_SQL_KEYWORDS) + [kw.lower() for kw in _SQL_KEYWORDS]

        if tables:
            words.extend(tables)
        if column_map:
            for cols in column_map.values():
                words.extend(cols)

        completer = WordCompleter(words, ignore_case=True)

        session = self._get_session()
        try:
            text = session.prompt(
                HTML("<b>SQL▸ </b>"),
                completer=completer,
                mouse_support=True,
                complete_while_typing=False,
            )
            return text.strip() if text else None
        except (KeyboardInterrupt, EOFError):
            return None

    # ── value input (insert / update) ─────────────────────────────────────────

    def get_value_input(self, prompt_text: str) -> Optional[str]:
        """Prompt for a single column value.  Returns ``None`` on cancel."""
        result = questionary.text(
            prompt_text,
            style=CUSTOM_STYLE,
        ).ask()
        return result  # may be None if the user presses Ctrl-C

    # ── auth prompts ──────────────────────────────────────────────────────────

    def get_username_input(self, prompt_text: str = "Username:") -> Optional[str]:
        """Prompt for a username."""
        result = questionary.text(
            prompt_text,
            style=CUSTOM_STYLE,
        ).ask()
        return result.strip() if result else None

    def get_password_input(
        self, prompt_text: str = "Password:"
    ) -> Optional[str]:
        """Prompt for a password (masked with ``*``)."""
        result = questionary.password(
            prompt_text,
            style=CUSTOM_STYLE,
        ).ask()
        return result if result else None

    # ── internals ─────────────────────────────────────────────────────────────

    def _get_session(self) -> PromptSession:
        if self._session is None:
            self._session = PromptSession(history=self._history)
        return self._session
