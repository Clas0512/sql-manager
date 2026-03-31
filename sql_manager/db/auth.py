"""
Database account and password management.

Passwords are salted and hashed with SHA-256 via the standard-library
``hashlib`` module — no external dependency required.  Every operation
is expressed as a parameterised SQL statement executed through the
shared :class:`ConnectionManager`.

Roles
-----
``admin``   – full access, can manage other accounts.
``editor``  – can read and write data.
``viewer``  – read-only access.

An account is automatically **locked** after
:data:`~sql_manager.config.MAX_FAILED_ATTEMPTS` consecutive wrong
password entries.  An admin can unlock it manually.
"""

import hashlib
import secrets
from datetime import datetime
from typing import Any, Dict, List, Optional

from sql_manager.config import MAX_FAILED_ATTEMPTS, VALID_ROLES
from sql_manager.db.connection import ConnectionManager

# ── Table DDL (executed by the seeder alongside the other tables) ─────────────

ACCOUNTS_DDL: str = """
CREATE TABLE IF NOT EXISTS db_accounts (
    id              INTEGER  PRIMARY KEY AUTOINCREMENT,
    username        TEXT     NOT NULL UNIQUE,
    password_hash   TEXT     NOT NULL,
    salt            TEXT     NOT NULL,
    role            TEXT     NOT NULL DEFAULT 'viewer'
                             CHECK(role IN ('admin', 'editor', 'viewer')),
    is_locked       BOOLEAN  NOT NULL DEFAULT 0,
    failed_attempts INTEGER  NOT NULL DEFAULT 0,
    last_login      DATETIME,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

# ── Hashing helpers ───────────────────────────────────────────────────────────


def _generate_salt() -> str:
    """Return a random 32-byte hex salt."""
    return secrets.token_hex(32)


def _hash_password(password: str, salt: str) -> str:
    """Derive a SHA-256 hex digest from *salt* + *password*."""
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


# ── AuthManager ───────────────────────────────────────────────────────────────


class AuthManager:
    """CRUD + authentication service for the ``db_accounts`` table."""

    def __init__(self, connection: ConnectionManager) -> None:
        self.connection = connection

    # ── list / get ─────────────────────────────────────────────────────────

    def list_accounts(self) -> List[Dict[str, Any]]:
        """Return every account (sensitive fields excluded)."""
        with self.connection.cursor() as cur:
            cur.execute(
                "SELECT id, username, role, is_locked, "
                "failed_attempts, last_login, created_at, updated_at "
                "FROM db_accounts ORDER BY id"
            )
            columns = [d[0] for d in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def get_account(self, username: str) -> Optional[Dict[str, Any]]:
        """Fetch a single account (all columns, including hash/salt)."""
        with self.connection.cursor() as cur:
            cur.execute(
                "SELECT * FROM db_accounts WHERE username = ?",
                (username,),
            )
            if cur.description is None:
                return None
            columns = [d[0] for d in cur.description]
            row = cur.fetchone()
            return dict(zip(columns, row)) if row else None

    # ── create ─────────────────────────────────────────────────────────────

    def create_account(
        self,
        username: str,
        password: str,
        role: str = "viewer",
    ) -> bool:
        """Create a new account.  Returns ``True`` on success."""
        if role not in VALID_ROLES:
            raise ValueError(
                f"Invalid role '{role}'. Must be one of {VALID_ROLES}"
            )

        salt = _generate_salt()
        password_hash = _hash_password(password, salt)

        with self.connection.cursor() as cur:
            cur.execute(
                "INSERT INTO db_accounts "
                "(username, password_hash, salt, role) "
                "VALUES (?, ?, ?, ?)",
                (username, password_hash, salt, role),
            )
        return True

    # ── authenticate ───────────────────────────────────────────────────────

    def authenticate(
        self, username: str, password: str
    ) -> Dict[str, Any]:
        """Verify credentials.

        Returns a dict with keys ``success`` (bool), ``message`` (str),
        and on success an ``account`` dict (hash/salt stripped).
        """
        account = self.get_account(username)
        if account is None:
            return {"success": False, "message": "Account not found."}

        if account["is_locked"]:
            return {
                "success": False,
                "message": "Account is locked — contact an admin.",
            }

        expected = _hash_password(password, account["salt"])
        if account["password_hash"] != expected:
            self._record_failed_attempt(
                username, account["failed_attempts"]
            )
            remaining = (
                MAX_FAILED_ATTEMPTS - account["failed_attempts"] - 1
            )
            if remaining <= 0:
                return {
                    "success": False,
                    "message": "Wrong password. Account is now LOCKED.",
                }
            return {
                "success": False,
                "message": (
                    f"Wrong password. {remaining} attempt(s) remaining."
                ),
            }

        # Success — reset counter and record timestamp.
        self._record_login(username)
        safe = {
            k: v
            for k, v in account.items()
            if k not in ("password_hash", "salt")
        }
        return {
            "success": True,
            "message": "Login successful.",
            "account": safe,
        }

    # ── change password ────────────────────────────────────────────────────

    def change_password(
        self,
        username: str,
        old_password: str,
        new_password: str,
    ) -> Dict[str, Any]:
        """Change password after verifying the current one."""
        account = self.get_account(username)
        if account is None:
            return {"success": False, "message": "Account not found."}

        expected = _hash_password(old_password, account["salt"])
        if account["password_hash"] != expected:
            return {
                "success": False,
                "message": "Current password is incorrect.",
            }

        salt = _generate_salt()
        new_hash = _hash_password(new_password, salt)

        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET password_hash = ?, salt = ?, updated_at = ? "
                "WHERE username = ?",
                (new_hash, salt, datetime.now().isoformat(), username),
            )
        return {
            "success": True,
            "message": "Password changed successfully.",
        }

    # ── admin: reset password ──────────────────────────────────────────────

    def reset_password(self, username: str, new_password: str) -> bool:
        """Admin-level forced password reset (unlocks the account too)."""
        salt = _generate_salt()
        new_hash = _hash_password(new_password, salt)

        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET password_hash = ?, salt = ?, "
                "    failed_attempts = 0, is_locked = 0, updated_at = ? "
                "WHERE username = ?",
                (
                    new_hash,
                    salt,
                    datetime.now().isoformat(),
                    username,
                ),
            )
            return cur.rowcount > 0

    # ── role management ────────────────────────────────────────────────────

    def change_role(self, username: str, new_role: str) -> bool:
        """Assign a new role to an existing account."""
        if new_role not in VALID_ROLES:
            raise ValueError(
                f"Invalid role '{new_role}'. Must be one of {VALID_ROLES}"
            )

        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts SET role = ?, updated_at = ? "
                "WHERE username = ?",
                (new_role, datetime.now().isoformat(), username),
            )
            return cur.rowcount > 0

    # ── lock / unlock ──────────────────────────────────────────────────────

    def unlock_account(self, username: str) -> bool:
        """Clear the lock flag and reset the failed-attempt counter."""
        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET is_locked = 0, failed_attempts = 0, updated_at = ? "
                "WHERE username = ?",
                (datetime.now().isoformat(), username),
            )
            return cur.rowcount > 0

    def lock_account(self, username: str) -> bool:
        """Manually lock an account."""
        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET is_locked = 1, updated_at = ? "
                "WHERE username = ?",
                (datetime.now().isoformat(), username),
            )
            return cur.rowcount > 0

    # ── delete ─────────────────────────────────────────────────────────────

    def delete_account(self, username: str) -> bool:
        """Permanently remove an account."""
        with self.connection.cursor() as cur:
            cur.execute(
                "DELETE FROM db_accounts WHERE username = ?",
                (username,),
            )
            return cur.rowcount > 0

    # ── internals ──────────────────────────────────────────────────────────

    def _record_failed_attempt(
        self, username: str, current_failures: int
    ) -> None:
        new_count = current_failures + 1
        locked = 1 if new_count >= MAX_FAILED_ATTEMPTS else 0
        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET failed_attempts = ?, is_locked = ?, updated_at = ? "
                "WHERE username = ?",
                (
                    new_count,
                    locked,
                    datetime.now().isoformat(),
                    username,
                ),
            )

    def _record_login(self, username: str) -> None:
        now = datetime.now().isoformat()
        with self.connection.cursor() as cur:
            cur.execute(
                "UPDATE db_accounts "
                "SET failed_attempts = 0, last_login = ?, updated_at = ? "
                "WHERE username = ?",
                (now, now, username),
            )
