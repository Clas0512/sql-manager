"""
Central configuration for SQL Manager.

All tunables live here so they can be changed in one place.
The database path can also be overridden via the SQL_MANAGER_DB
environment variable.
"""

import os
from pathlib import Path

# ── Database ──────────────────────────────────────────────────────────────────
DEFAULT_DB_PATH: str = os.environ.get(
    "SQL_MANAGER_DB",
    str(Path(__file__).parent.parent / "data" / "sample.db"),
)

# ── Display ───────────────────────────────────────────────────────────────────
APP_TITLE: str = "SQL Manager"
APP_VERSION: str = "1.0.0"
PAGE_SIZE: int = 20

# ── History ───────────────────────────────────────────────────────────────────
MAX_QUERY_HISTORY: int = 100

# ── Authentication ───────────────────────────────────────────────────────────
AUTH_DB_PATH: str = os.environ.get(
    "SQL_MANAGER_AUTH_DB",
    str(Path(__file__).parent.parent / "data" / "auth.db"),
)
MAX_FAILED_ATTEMPTS: int = 5
VALID_ROLES = ("admin", "editor", "viewer")

# ── Version Control (Commits & Branches) ──────────────────────────────────────
VCS_ENABLED: bool = True
VCS_PERSISTENCE_PATH: str = os.environ.get(
    "SQL_MANAGER_VCS",
    str(Path(__file__).parent.parent / "data" / "vcs.json"),
)
