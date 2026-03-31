"""
Interactive menu system.

Every user-facing selection is routed through this module so that
arrow-key / mouse-click behaviour is consistent everywhere.
Built on *questionary* (prompt-toolkit under the hood).
"""

from typing import Any, Dict, List, Optional

import questionary
from questionary import Choice, Separator, Style

# ── Shared theme ──────────────────────────────────────────────────────────────

CUSTOM_STYLE = Style(
    [
        ("qmark", "fg:cyan bold"),
        ("question", "fg:white bold"),
        ("answer", "fg:green bold"),
        ("pointer", "fg:cyan bold"),
        ("highlighted", "fg:cyan bold"),
        ("selected", "fg:green"),
        ("separator", "fg:magenta"),
        ("instruction", "fg:gray italic"),
        ("text", "fg:white"),
    ]
)

_INSTRUCTION = "(↑↓ arrow keys / mouse click, Enter to confirm)"


class MenuManager:
    """Central hub for every interactive selection prompt."""

    # ── main menu ─────────────────────────────────────────────────────────────

    def show_main_menu(self) -> Optional[str]:
        """Display the top-level action menu."""
        choices = [
            Choice("📊  Browse Tables", value="browse"),
            Choice("🔍  Execute Custom Query", value="execute"),
            Choice("📝  Stored Queries", value="stored"),
            Choice("💡  Query Suggestions", value="suggest"),
            Separator(),
            Choice("🏗️   Schema Inspector", value="schema"),
            Choice("➕  Insert Record", value="insert"),
            Choice("✏️   Update Record", value="update"),
            Choice("🗑️   Delete Record", value="delete"),
            Separator(),
            Choice("🌱  Seed / Reset Database", value="seed"),
            Choice("🚪  Exit", value="exit"),
        ]
        return questionary.select(
            "What would you like to do?",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_INSTRUCTION,
        ).ask()

    # ── table picker ──────────────────────────────────────────────────────────

    def select_table(
        self,
        tables: List[str],
        inspector: Any = None,
    ) -> Optional[str]:
        """Let the user pick a table (with optional row-count hints)."""
        choices: List[Any] = []
        for table in tables:
            label = table
            if inspector:
                count = inspector.get_row_count(table)
                label = f"{table}  ({count} rows)"
            choices.append(Choice(label, value=table))
        choices.append(Separator())
        choices.append(Choice("← Back", value=None))

        return questionary.select(
            "Select a table:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_INSTRUCTION,
        ).ask()

    # ── stored query picker ───────────────────────────────────────────────────

    def select_stored_query(self, names: List[str]) -> Optional[str]:
        """Let the user pick a stored query by name."""
        choices = [Choice(n, value=n) for n in names]
        choices.append(Separator())
        choices.append(Choice("← Back", value=None))

        return questionary.select(
            "Select a stored query:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_INSTRUCTION,
        ).ask()

    # ── suggestion picker ─────────────────────────────────────────────────────

    def select_suggestion(self, labels: List[str]) -> Optional[str]:
        """Let the user pick a suggested query."""
        choices = [Choice(label, value=label) for label in labels]
        choices.append(Separator())
        choices.append(Choice("← Back", value=None))

        return questionary.select(
            "Select a suggestion to execute:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_INSTRUCTION,
        ).ask()

    # ── pagination ────────────────────────────────────────────────────────────

    def select_page_action(
        self, current_page: int, total_pages: int
    ) -> Optional[str]:
        """Show pagination controls and return the chosen action."""
        choices: List[Any] = []
        if current_page < total_pages - 1:
            choices.append(Choice("→  Next Page", value="next"))
        if current_page > 0:
            choices.append(Choice("←  Previous Page", value="prev"))
        choices.append(Separator())
        choices.append(Choice("← Back to Menu", value="back"))

        return questionary.select(
            f"Page {current_page + 1} of {total_pages}",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_INSTRUCTION,
        ).ask()

    # ── record multi-select (delete) ──────────────────────────────────────────

    def select_records_to_delete(
        self, choices_data: List[Dict[str, str]]
    ) -> Optional[List[str]]:
        """Checkbox selection of records to delete."""
        choices = [
            Choice(item["name"], value=item["value"])
            for item in choices_data
        ]
        return questionary.checkbox(
            "Select records to delete (Space to toggle, Enter to confirm):",
            choices=choices,
            style=CUSTOM_STYLE,
        ).ask()

    # ── simple confirm ────────────────────────────────────────────────────────

    def confirm(self, message: str, default: bool = True) -> bool:
        """Yes / No confirmation prompt."""
        result = questionary.confirm(
            message, default=default, style=CUSTOM_STYLE
        ).ask()
        return bool(result)
