"""
Interactive menu system.

Every user-facing selection is routed through this module so that
arrow-key / mouse-click behaviour is consistent everywhere.
Built on *questionary* (prompt-toolkit under the hood).

**Mouse support** — Terminal emulators that understand the *xterm
mouse-tracking protocol* (virtually all modern ones) report mouse
events as special escape-sequence bytes.  ``prompt_toolkit`` —
the engine beneath ``questionary`` — understands these sequences
and exposes them as ``MouseEvent`` objects.

Questionary's ``select``/``checkbox`` prompts accept a
``mouse_support=True`` kwarg that is forwarded to the underlying
``prompt_toolkit.Application``, which turns on mouse tracking.
However questionary's ``InquirerControl`` never implements a
``mouse_handler``, so the events are silently ignored.

This module **patches** ``InquirerControl.mouse_handler`` once at
import time so that:

* **Clicking** an item in a ``select`` menu moves the pointer there
  (the user then presses Enter to confirm).
* **Double-clicking** an item in a ``select`` menu immediately selects
  and confirms that item (like double-clicking a file to open it).
* **Clicking** an item in a ``checkbox`` menu moves the pointer
  there **and** toggles the checkbox in one action.
"""

import time
from typing import Any, Dict, List, Optional

import questionary
from prompt_toolkit.application.current import get_app
from prompt_toolkit.mouse_events import MouseEvent, MouseEventType
from questionary import Choice, Separator, Style
from questionary.prompts.common import InquirerControl

# ──────────────────────────────────────────────────────────────────────────────
#  Double-click detection state (module-level, simple and effective)
# ──────────────────────────────────────────────────────────────────────────────

_DOUBLE_CLICK_THRESHOLD_SEC = 0.4  # clicks within this are "double-click"
_last_click: Dict[str, Any] = {"index": None, "time": 0.0}


def _is_double_click(index: int) -> bool:
    """Return True if this click is a double-click on the same row."""
    global _last_click
    now = time.monotonic()
    same_row = _last_click["index"] == index
    fast_enough = (now - _last_click["time"]) < _DOUBLE_CLICK_THRESHOLD_SEC
    _last_click["index"] = index
    _last_click["time"] = now
    return same_row and fast_enough


# ──────────────────────────────────────────────────────────────────────────────
#  One-time monkey-patch: give InquirerControl real mouse handling
# ──────────────────────────────────────────────────────────────────────────────

def _inquirer_mouse_handler(
    self: InquirerControl, mouse_event: MouseEvent
) -> None:
    """Handle mouse-click events on selectable menu items.

    * **MOUSE_UP** on a valid (non-separator, non-disabled) row moves the
      pointer to that row.
    * **Double-click** (two MOUSE_UP within ~400ms on same row) in a
      ``select`` menu immediately confirms that choice — like double-click
      to open a file.
    * In *checkbox* mode, a click also toggles the item.
    * Every other event type is silently consumed.
    """
    if mouse_event.event_type != MouseEventType.MOUSE_UP:
        return None                     # consume scroll / drag silently

    index = mouse_event.position.y
    choices = self.filtered_choices

    if not (0 <= index < len(choices)):
        return None

    choice = choices[index]
    if isinstance(choice, Separator) or choice.disabled:
        return None

    self.pointed_at = index

    # ── Double-click: immediately accept for select prompts ──────────────────
    # We detect double-click by tracking consecutive clicks on same row.
    # For checkbox prompts (_click_toggles=True), double-click just toggles
    # twice (no-op visually) — single-click already toggles. We still allow
    # double-click to confirm current selections for power users.
    if _is_double_click(index):
        # Mark as answered so questionary exits the prompt loop
        self.is_answered = True
        # For select: return the pointed-at choice value
        # For checkbox: return currently selected values (or pointed if none)
        if getattr(self, "_click_toggles", False):
            # Checkbox: ensure the double-clicked item is included
            if choice.value not in self.selected_options:
                self.selected_options.append(choice.value)
            # Exit with list of selected values
            try:
                get_app().exit(result=list(self.selected_options))
            except Exception:
                pass  # graceful fallback: is_answered will cause normal exit
        else:
            # Select: exit with the pointed-at value
            try:
                get_app().exit(result=choice.value)
            except Exception:
                pass
        return None

    # ── Single click: toggle checkbox if in checkbox mode ────────────────────
    if getattr(self, "_click_toggles", False):
        if choice.value in self.selected_options:
            self.selected_options.remove(choice.value)
        else:
            self.selected_options.append(choice.value)

    return None                         # event consumed, pointer already moved


# Apply the patch exactly once.
InquirerControl.mouse_handler = _inquirer_mouse_handler  # type: ignore[assignment]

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

_SELECT_HINT = "(↑↓ keys / mouse click, Enter to confirm)"
_CHECK_HINT = "(↑↓ keys / mouse click to toggle, Enter to confirm)"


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
            Choice("👥  User Management", value="users"),
            Choice("🌱  Seed / Reset Database", value="seed"),
            Choice("🌿  Version Control (Commits & Branches)", value="vcs"),
            Choice("🚪  Exit", value="exit"),
        ]
        return questionary.select(
            "What would you like to do?",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_SELECT_HINT,
            mouse_support=True,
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
            instruction=_SELECT_HINT,
            mouse_support=True,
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
            instruction=_SELECT_HINT,
            mouse_support=True,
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
            instruction=_SELECT_HINT,
            mouse_support=True,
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
            instruction=_SELECT_HINT,
            mouse_support=True,
        ).ask()

    # ── record multi-select (delete) ──────────────────────────────────────────

    def select_records_to_delete(
        self, choices_data: List[Dict[str, str]]
    ) -> Optional[List[str]]:
        """Checkbox selection of records to delete.

        Mouse clicks both move the pointer AND toggle the checkbox.
        """
        choices = [
            Choice(item["name"], value=item["value"])
            for item in choices_data
        ]

        question = questionary.checkbox(
            "Select records to delete:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_CHECK_HINT,
            mouse_support=True,
        )
        # Tell our mouse handler to toggle on click (checkbox mode).
        _enable_click_toggle(question)

        return question.ask()

    # ── user management submenu ───────────────────────────────────────────────

    def show_user_management_menu(self) -> Optional[str]:
        """Display the user / password management submenu."""
        choices = [
            Choice("👤  List Accounts",       value="list"),
            Choice("➕  Create Account",       value="create"),
            Choice("🔑  Change Password",      value="change_pw"),
            Choice("🔄  Reset Password (Admin)", value="reset_pw"),
            Choice("🏷️   Change Role",          value="change_role"),
            Choice("🔓  Unlock Account",       value="unlock"),
            Choice("🔒  Lock Account",         value="lock"),
            Choice("🗑️   Delete Account",       value="delete_acct"),
            Choice("🔐  Test Login",           value="test_login"),
            Separator(),
            Choice("← Back", value=None),
        ]
        return questionary.select(
            "User Management:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_SELECT_HINT,
            mouse_support=True,
        ).ask()

    # ── account picker ─────────────────────────────────────────────────────

    def select_account(
        self, accounts: List[Dict[str, Any]]
    ) -> Optional[str]:
        """Let the user pick an account by username."""
        choices: List[Any] = []
        for acct in accounts:
            lock_icon = "🔒" if acct["is_locked"] else "🔓"
            label = (
                f"{acct['username']}  "
                f"({acct['role']}, {lock_icon})"
            )
            choices.append(Choice(label, value=acct["username"]))
        choices.append(Separator())
        choices.append(Choice("← Back", value=None))

        return questionary.select(
            "Select an account:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_SELECT_HINT,
            mouse_support=True,
        ).ask()

    # ── role picker ────────────────────────────────────────────────────────

    def select_role(self) -> Optional[str]:
        """Let the user pick a role."""
        choices = [
            Choice("admin   - Full access, manage accounts", value="admin"),
            Choice("editor  - Read and write data",          value="editor"),
            Choice("viewer  - Read-only access",             value="viewer"),
            Separator(),
            Choice("← Cancel", value=None),
        ]
        return questionary.select(
            "Select a role:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_SELECT_HINT,
            mouse_support=True,
        ).ask()

    # ── simple confirm ────────────────────────────────────────────────────────

    def confirm(self, message: str, default: bool = True) -> bool:
        """Yes / No confirmation prompt."""
        result = questionary.confirm(
            message, default=default, style=CUSTOM_STYLE
        ).ask()
        return bool(result)

    # ── version control submenu ───────────────────────────────────────────────

    def show_version_control_menu(self) -> Optional[str]:
        """Display the version control (commits & branches) submenu."""
        choices = [
            Choice("📋  View Commits & Branches", value="view"),
            Choice("🌱  Create New Branch",       value="create_branch"),
            Choice("🔄  Switch Branch",           value="switch_branch"),
            Choice("🗑️   Delete Branch",          value="delete_branch"),
            Choice("🔍  View Commit Detail",      value="view_commit"),
            Separator(),
            Choice("← Back", value="back"),
        ]
        return questionary.select(
            "Version Control:",
            choices=choices,
            style=CUSTOM_STYLE,
            instruction=_SELECT_HINT,
            mouse_support=True,
        ).ask()


# ── helpers ───────────────────────────────────────────────────────────────────

def _enable_click_toggle(question: questionary.Question) -> None:
    """Walk the layout tree and set ``_click_toggles`` on InquirerControl.

    This flag tells our patched ``mouse_handler`` to also toggle the
    checkbox when the user clicks an item.
    """
    try:
        for window in question.application.layout.find_all_windows():
            if isinstance(window.content, InquirerControl):
                window.content._click_toggles = True
    except Exception:
        pass  # graceful degradation — toggle falls back to Space key
