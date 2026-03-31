"""
Database seeders package.

Provides fake-data seeders for testing the SQL Manager tool across
different database backends (SQLite, PostgreSQL, MySQL, etc.).

Modules:
    - universal: UniversalSeeder — works with any BaseConnectionManager,
      creates sample tables and fills them with fake rows.
"""

from .universal import UniversalSeeder  # noqa: F401
