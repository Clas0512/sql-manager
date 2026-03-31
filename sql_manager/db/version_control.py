"""
Version control system for database operations.

Provides git-like functionality for database management:
    - Commits: Snapshot of database state after operations
    - Branches: Named alternate states / timelines
    - Visualization: Rich display of commit history and branch tree

Design goals:
    - Modular: Easy to extend with new backends (file, DB-backed, etc.)
    - Readable: Clear separation of concerns
    - Improvable: Well-typed, documented, and testable

Storage backend (default): In-memory with optional JSON persistence.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional


# ═══════════════════════════════════════════════════════════════════════════════
#  Data Models
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class Commit:
    """
    Represents a single committed database operation.

    Attributes:
        commit_id: Unique identifier (short hash-like string).
        timestamp: Unix epoch seconds when commit was created.
        message: Human-readable description of the change.
        query: The SQL statement that was executed.
        params: Parameters used with the query (for security/logging).
        rowcount: Number of rows affected (INSERT/UPDATE/DELETE).
        author: Username or identifier of who made the change.
        branch: Name of the branch this commit belongs to.
    """

    commit_id: str
    timestamp: float
    message: str
    query: str
    params: tuple = field(default_factory=tuple)
    rowcount: int = 0
    author: str = "unknown"
    branch: str = "main"

    # ── Convenience Properties ────────────────────────────────────────────────

    @property
    def datetime(self) -> datetime:
        """Return the commit timestamp as a datetime object."""
        return datetime.fromtimestamp(self.timestamp)

    @property
    def short_id(self) -> str:
        """Return a short 8-char identifier for display."""
        return self.commit_id[:8]

    @property
    def formatted_time(self) -> str:
        """Return human-readable time string."""
        return self.datetime.strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class Branch:
    """
    Represents a named branch pointing to a commit chain.

    Attributes:
        name: Unique branch identifier (e.g., "main", "feature-x").
        head_commit_id: ID of the latest commit on this branch.
        created_at: When the branch was created.
        description: Optional human-readable description.
    """

    name: str
    head_commit_id: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    description: str = ""

    @property
    def datetime(self) -> datetime:
        """Return creation time as datetime."""
        return datetime.fromtimestamp(self.created_at)


# ═══════════════════════════════════════════════════════════════════════════════
#  Version Control Manager
# ═══════════════════════════════════════════════════════════════════════════════


class VersionControlManager:
    """
    Manages commits and branches for a database session.

    Usage:
        >>> vcm = VersionControlManager()
        >>> vcm.create_branch("feature-a")
        >>> vcm.commit("Added users table", "CREATE TABLE users (...)", rowcount=0)
        >>> commits = vcm.get_commit_history(branch="main")
        >>> vcm.visualize()  # returns structured data for display
    """

    def __init__(
        self,
        persistence_path: Optional[str] = None,
        default_author: str = "user",
    ) -> None:
        """
        Initialize the version control manager.

        Args:
            persistence_path: Optional path to JSON file for persistence.
                              If None, history is in-memory only.
            default_author: Default author name for commits.
        """
        self.persistence_path = persistence_path
        self.default_author = default_author

        # In-memory stores
        self._commits: Dict[str, Commit] = {}
        self._branches: Dict[str, Branch] = {}
        self._current_branch: str = "main"

        # Initialize default branch
        self._branches["main"] = Branch(name="main", description="Default branch")

        # Load persisted data if available
        if persistence_path and os.path.exists(persistence_path):
            self._load()

    # ── Branch Operations ─────────────────────────────────────────────────────

    def create_branch(
        self,
        name: str,
        from_branch: Optional[str] = None,
        description: str = "",
    ) -> Branch:
        """
        Create a new branch.

        Args:
            name: Name for the new branch (must be unique).
            from_branch: Branch to copy head from. Defaults to current.
            description: Optional description.

        Returns:
            The newly created Branch object.

        Raises:
            ValueError: If branch name already exists.
        """
        if name in self._branches:
            raise ValueError(f"Branch '{name}' already exists.")

        source = from_branch or self._current_branch
        source_branch = self._branches.get(source)
        if source_branch is None:
            raise ValueError(f"Source branch '{source}' does not exist.")

        new_branch = Branch(
            name=name,
            head_commit_id=source_branch.head_commit_id,
            description=description,
        )
        self._branches[name] = new_branch
        self._save()
        return new_branch

    def switch_branch(self, name: str) -> Branch:
        """
        Switch the current working branch.

        Args:
            name: Name of the branch to switch to.

        Returns:
            The Branch object now active.

        Raises:
            ValueError: If branch does not exist.
        """
        if name not in self._branches:
            raise ValueError(f"Branch '{name}' does not exist.")
        self._current_branch = name
        return self._branches[name]

    def delete_branch(self, name: str, force: bool = False) -> bool:
        """
        Delete a branch.

        Args:
            name: Name of branch to delete.
            force: If True, delete even if it has commits.

        Returns:
            True if deleted, False if protected or not found.

        Raises:
            ValueError: If trying to delete 'main' without force.
        """
        if name == "main" and not force:
            raise ValueError("Cannot delete 'main' branch without force=True.")
        if name not in self._branches:
            return False

        del self._branches[name]
        if self._current_branch == name:
            self._current_branch = "main"
        self._save()
        return True

    def list_branches(self) -> List[Branch]:
        """Return all branches sorted by creation time (newest first)."""
        return sorted(
            self._branches.values(),
            key=lambda b: b.created_at,
            reverse=True,
        )

    @property
    def current_branch(self) -> Branch:
        """Return the currently active branch."""
        return self._branches[self._current_branch]

    # ── Commit Operations ─────────────────────────────────────────────────────

    def commit(
        self,
        message: str,
        query: str,
        params: tuple = (),
        rowcount: int = 0,
        author: Optional[str] = None,
    ) -> Commit:
        """
        Create a new commit on the current branch.

        Args:
            message: Human-readable summary of the change.
            query: The SQL statement executed.
            params: Query parameters (for logging).
            rowcount: Rows affected by the operation.
            author: Override the default author.

        Returns:
            The newly created Commit object.
        """
        commit_id = self._generate_commit_id()
        commit = Commit(
            commit_id=commit_id,
            timestamp=time.time(),
            message=message,
            query=query,
            params=params,
            rowcount=rowcount,
            author=author or self.default_author,
            branch=self._current_branch,
        )

        self._commits[commit_id] = commit

        # Update branch head
        branch = self._branches[self._current_branch]
        branch.head_commit_id = commit_id

        self._save()
        return commit

    def get_commit(self, commit_id: str) -> Optional[Commit]:
        """Retrieve a commit by its ID (full or short)."""
        # Try full ID first
        if commit_id in self._commits:
            return self._commits[commit_id]
        # Try short ID match
        for cid, c in self._commits.items():
            if cid.startswith(commit_id):
                return c
        return None

    def get_commit_history(
        self,
        branch: Optional[str] = None,
        limit: int = 50,
    ) -> List[Commit]:
        """
        Return commit history for a branch (newest first).

        Args:
            branch: Branch name. Defaults to current branch.
            limit: Maximum number of commits to return.

        Returns:
            List of Commit objects, most recent first.
        """
        branch_name = branch or self._current_branch
        target_branch = self._branches.get(branch_name)
        if target_branch is None:
            return []

        # Walk back from head (simple linear for now; no merge tracking)
        history: List[Commit] = []
        current_id = target_branch.head_commit_id
        visited = set()

        while current_id and len(history) < limit:
            if current_id in visited:
                break  # safety against loops
            visited.add(current_id)

            commit = self._commits.get(current_id)
            if commit is None:
                break
            history.append(commit)
            # In this simple model, commits don't store parent pointers.
            # For linear history, we use insertion order by timestamp.
            # To support real graphs, add parent_commit_id to Commit.
            current_id = None  # stop after one pass for linear model

        # Fallback: return all commits on this branch sorted by time desc
        branch_commits = [
            c for c in self._commits.values() if c.branch == branch_name
        ]
        branch_commits.sort(key=lambda c: c.timestamp, reverse=True)
        return branch_commits[:limit]

    def get_all_commits(self, limit: int = 100) -> List[Commit]:
        """Return all commits across all branches, newest first."""
        all_commits = list(self._commits.values())
        all_commits.sort(key=lambda c: c.timestamp, reverse=True)
        return all_commits[:limit]

    # ── Visualization Data ────────────────────────────────────────────────────

    def visualize(self) -> Dict[str, Any]:
        """
        Return structured data for rich visualization of branches and commits.

        Returns:
            A dict with keys:
                - branches: list of branch display info
                - commits: list of commit display info (all branches)
                - current_branch: name of active branch
        """
        branches = []
        for b in self.list_branches():
            head_short = None
            if b.head_commit_id:
                head_short = b.head_commit_id[:8]
            branches.append({
                "name": b.name,
                "head": head_short or "-",
                "created": b.formatted_time if hasattr(b, 'formatted_time')
                           else datetime.fromtimestamp(b.created_at).strftime("%Y-%m-%d %H:%M"),
                "description": b.description or "",
                "is_current": (b.name == self._current_branch),
            })

        commits = []
        for c in self.get_all_commits(limit=100):
            commits.append({
                "id": c.short_id,
                "branch": c.branch,
                "author": c.author,
                "time": c.formatted_time,
                "message": c.message,
                "rowcount": c.rowcount,
                "query_preview": (c.query[:60] + "...") if len(c.query) > 60 else c.query,
            })

        return {
            "branches": branches,
            "commits": commits,
            "current_branch": self._current_branch,
        }

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save(self) -> None:
        """Persist state to JSON file if persistence_path is set."""
        if not self.persistence_path:
            return

        data = {
            "commits": {k: asdict(v) for k, v in self._commits.items()},
            "branches": {k: asdict(v) for k, v in self._branches.items()},
            "current_branch": self._current_branch,
        }

        # Convert tuples to lists for JSON
        for c in data["commits"].values():
            if isinstance(c.get("params"), tuple):
                c["params"] = list(c["params"])

        with open(self.persistence_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load(self) -> None:
        """Load persisted state from JSON file."""
        if not self.persistence_path or not os.path.exists(self.persistence_path):
            return

        with open(self.persistence_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Restore commits
        self._commits = {}
        for k, v in data.get("commits", {}).items():
            v["params"] = tuple(v.get("params", []))
            self._commits[k] = Commit(**v)

        # Restore branches
        self._branches = {}
        for k, v in data.get("branches", {}).items():
            self._branches[k] = Branch(**v)

        self._current_branch = data.get("current_branch", "main")

    # ── Internals ─────────────────────────────────────────────────────────────

    def _generate_commit_id(self) -> str:
        """Generate a unique commit identifier (12-char hex)."""
        import hashlib
        raw = f"{time.time()}-{os.urandom(8).hex()}"
        return hashlib.sha1(raw.encode()).hexdigest()[:12]
