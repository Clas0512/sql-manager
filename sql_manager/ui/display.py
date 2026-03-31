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

    # ── account display ──────────────────────────────────────────────────────

    def show_accounts_table(
        self, accounts: List[Dict[str, Any]]
    ) -> None:
        """Render the account list as a rich table."""
        if not accounts:
            self.console.print("[yellow]  No accounts found.[/yellow]\n")
            return

        table = Table(
            title="👥 Database Accounts",
            box=box.ROUNDED,
            show_lines=True,
            highlight=True,
        )
        for header in (
            "ID", "Username", "Role", "Locked", "Failed",
            "Last Login", "Created",
        ):
            table.add_column(header, style="cyan")

        for acct in accounts:
            lock_display = "[red]YES[/red]" if acct["is_locked"] else "[green]No[/green]"
            failed = str(acct["failed_attempts"])
            last_login = str(acct["last_login"] or "Never")
            table.add_row(
                str(acct["id"]),
                acct["username"],
                self._role_badge(acct["role"]),
                lock_display,
                failed,
                last_login,
                str(acct["created_at"]),
            )

        self.console.print(table)
        self.console.print(
            f"  [dim]{len(accounts)} account(s)[/dim]\n"
        )

    def show_account_detail(self, account: Dict[str, Any]) -> None:
        """Show a single account as a detail panel."""
        lock_str = "🔒 LOCKED" if account.get("is_locked") else "🔓 Active"
        lines = [
            f"[cyan]Username:[/cyan]  {account['username']}",
            f"[cyan]Role:[/cyan]      {account['role']}",
            f"[cyan]Status:[/cyan]    {lock_str}",
            f"[cyan]Failed:[/cyan]    {account.get('failed_attempts', 0)}",
            f"[cyan]Last Login:[/cyan] {account.get('last_login') or 'Never'}",
            f"[cyan]Created:[/cyan]   {account.get('created_at', '')}",
        ]
        self.console.print(
            Panel(
                "\n".join(lines),
                title=f"Account: {account['username']}",
                border_style="cyan",
                expand=False,
            )
        )

    @staticmethod
    def _role_badge(role: str) -> str:
        """Return a colour-coded role label."""
        colours = {
            "admin": "[bold red]admin[/bold red]",
            "editor": "[bold yellow]editor[/bold yellow]",
            "viewer": "[bold green]viewer[/bold green]",
        }
        return colours.get(role, role)

    # ── version control: commits & branches ───────────────────────────────────

    def show_branches_table(self, branches: List[Dict[str, Any]]) -> None:
        """
        Render the branches list as a rich table.

        Args:
            branches: List of dicts with keys:
                name, head, created, description, is_current
        """
        if not branches:
            self.console.print("[yellow]  No branches found.[/yellow]\n")
            return

        table = Table(
            title="🌿 Branches",
            box=box.ROUNDED,
            show_lines=True,
            highlight=True,
        )
        table.add_column("Current", style="green", justify="center")
        table.add_column("Name", style="cyan bold")
        table.add_column("HEAD", style="magenta")
        table.add_column("Created", style="dim")
        table.add_column("Description", style="white")

        for b in branches:
            marker = "→" if b.get("is_current") else ""
            table.add_row(
                marker,
                b["name"],
                b.get("head") or "-",
                b.get("created", ""),
                b.get("description", ""),
            )

        self.console.print(table)
        self.console.print(
            f"  [dim]{len(branches)} branch(es)[/dim]\n"
        )

    def show_commits_table(self, commits: List[Dict[str, Any]]) -> None:
        """
        Render the commit history as a rich table.

        Args:
            commits: List of dicts with keys:
                id, branch, author, time, message, rowcount, query_preview
        """
        if not commits:
            self.console.print("[yellow]  No commits yet.[/yellow]\n")
            return

        table = Table(
            title="📜 Commit History",
            box=box.ROUNDED,
            show_lines=True,
            highlight=True,
        )
        table.add_column("ID", style="magenta")
        table.add_column("Branch", style="cyan")
        table.add_column("Author", style="yellow")
        table.add_column("Time", style="dim")
        table.add_column("Message", style="white")
        table.add_column("Rows", style="green", justify="right")

        for c in commits:
            table.add_row(
                c["id"],
                c["branch"],
                c["author"],
                c["time"],
                c["message"],
                str(c.get("rowcount", 0)),
            )

        self.console.print(table)
        self.console.print(
            f"  [dim]{len(commits)} commit(s)[/dim]\n"
        )

    def show_commit_detail(self, commit: Dict[str, Any]) -> None:
        """Show a single commit as a detailed panel."""
        lines = [
            f"[cyan]ID:[/cyan]        {commit.get('id', '?')}",
            f"[cyan]Branch:[/cyan]    {commit.get('branch', '?')}",
            f"[cyan]Author:[/cyan]    {commit.get('author', '?')}",
            f"[cyan]Time:[/cyan]      {commit.get('time', '?')}",
            f"[cyan]Message:[/cyan]   {commit.get('message', '')}",
            f"[cyan]Rowcount:[/cyan]  {commit.get('rowcount', 0)}",
            "",
            "[dim]Query Preview:[/dim]",
            commit.get("query_preview", ""),
        ]
        self.console.print(
            Panel(
                "\n".join(lines),
                title="Commit Detail",
                border_style="magenta",
                expand=False,
            )
        )

    def show_version_control(
        self,
        branches: List[Dict[str, Any]],
        commits: List[Dict[str, Any]],
        current_branch: str,
    ) -> None:
        """
        Combined view: branches + commits (new tab visualization).

        Displays two panels side-by-side conceptually: first branches,
        then commits, with current branch highlighted.
        """
        self.console.print()
        self.console.print(
            Panel(
                f"[bold cyan]Current Branch:[/bold cyan] {current_branch}",
                border_style="cyan",
                expand=False,
            )
        )
        self.show_branches_table(branches)
        self.show_commits_table(commits)

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _cell(value: Any) -> str:
        """Convert any cell value to a display string."""
        if value is None:
            return "[dim]NULL[/dim]"
        return str(value)
