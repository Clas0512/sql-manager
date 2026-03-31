"""
Display manager.

All visual output (banners, result tables, schema panels, status
messages) is centralised here using the *rich* library.
"""

from typing import Any, Dict, List

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from sql_manager.config import APP_TITLE, APP_VERSION


class DisplayManager:
    """Pretty-prints every kind of output the application produces."""

    def __init__(self) -> None:
        self.console = Console()

    # ── banner ────────────────────────────────────────────────────────────────

    def show_banner(self) -> None:
        """Print the startup banner."""
        title = Text()
        title.append("🗄️  ", style="bold")
        title.append(APP_TITLE, style="bold cyan")
        title.append(f"  v{APP_VERSION}\n", style="dim")
        title.append(
            "Interactive Database Management Tool", style="italic white"
        )

        self.console.print()
        self.console.print(
            Panel(title, border_style="cyan", expand=False, padding=(1, 3))
        )
        self.console.print()

    # ── query results ─────────────────────────────────────────────────────────

    def show_query_result(
        self,
        rows: List[Dict[str, Any]],
        columns: List[str],
        title: str = "Query Results",
    ) -> None:
        """Render rows/columns as a rich table."""
        if not rows:
            self.console.print("[yellow]  No rows returned.[/yellow]\n")
            return

        table = Table(
            title=title, box=box.ROUNDED, show_lines=True, highlight=True
        )
        for col in columns:
            table.add_column(col, style="cyan", overflow="fold")

        for row in rows:
            table.add_row(*[self._cell(row.get(c)) for c in columns])

        self.console.print(table)
        self.console.print(
            f"  [dim]{len(rows)} row(s) returned[/dim]\n"
        )

    # ── schema display ────────────────────────────────────────────────────────

    def show_schema(
        self,
        table_name: str,
        columns: List[Dict[str, Any]],
        foreign_keys: List[Dict[str, str]],
        indexes: List[Dict[str, Any]],
        row_count: int,
    ) -> None:
        """Print a full schema report for a single table."""
        # ── Columns
        col_table = Table(
            title=f"🏗️  Schema: {table_name}  ({row_count} rows)",
            box=box.ROUNDED,
            show_lines=True,
        )
        for header in ("Name", "Type", "NOT NULL", "Default", "PK"):
            col_table.add_column(header, style="cyan")

        for c in columns:
            col_table.add_row(
                c["name"],
                c["type"],
                "✓" if c["not_null"] else "",
                str(c["default"]) if c["default"] is not None else "",
                "✓" if c["primary_key"] else "",
            )
        self.console.print(col_table)

        # ── Foreign Keys
        if foreign_keys:
            fk_table = Table(
                title="Foreign Keys", box=box.SIMPLE, show_lines=False
            )
            for header in ("Column", "References Table", "References Column"):
                fk_table.add_column(header, style="magenta")
            for fk in foreign_keys:
                fk_table.add_row(fk["from"], fk["table"], fk["to"])
            self.console.print(fk_table)

        # ── Indexes
        if indexes:
            idx_table = Table(
                title="Indexes", box=box.SIMPLE, show_lines=False
            )
            for header in ("Name", "Unique", "Columns"):
                idx_table.add_column(header, style="yellow")
            for idx in indexes:
                idx_table.add_row(
                    idx["name"],
                    "✓" if idx["unique"] else "",
                    ", ".join(idx["columns"]),
                )
            self.console.print(idx_table)

        self.console.print()

    # ── status messages ───────────────────────────────────────────────────────

    def show_error(self, message: str) -> None:
        self.console.print(f"\n[bold red]  ❌ Error:[/bold red] {message}\n")

    def show_success(self, message: str) -> None:
        self.console.print(f"\n[bold green]  ✅ {message}[/bold green]\n")

    def show_info(self, message: str) -> None:
        self.console.print(f"\n[bold blue]  ℹ️  {message}[/bold blue]\n")

    def show_warning(self, message: str) -> None:
        self.console.print(
            f"\n[bold yellow]  ⚠️  {message}[/bold yellow]\n"
        )

    def show_query_preview(self, query: str) -> None:
        """Show the SQL that is about to be executed."""
        self.console.print(
            Panel(
                query,
                title="SQL Preview",
                border_style="blue",
                expand=False,
            )
        )

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _cell(value: Any) -> str:
        """Convert any cell value to a display string."""
        if value is None:
            return "[dim]NULL[/dim]"
        return str(value)
