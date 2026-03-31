"""
Universal fake-data seeder for any database.

Creates a small but realistic sample database with:
    - 3 tables: users, products, orders
    - 15–30 fake rows total
    - Standard SQL (works on SQLite, PostgreSQL, MySQL)

Usage:
    >>> from sql_manager.db.connection import create_connection_manager
    >>> from sql_manager.db.seeders import UniversalSeeder
    >>> cm = create_connection_manager("sqlite", db_path=":memory:")
    >>> seeder = UniversalSeeder(cm)
    >>> seeder.seed()
    >>> # Now you have users, products, orders tables with fake data!
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any, List

from sql_manager.db.connection import BaseConnectionManager


# ═══════════════════════════════════════════════════════════════════════════════
#  Fake Data Pools
# ═══════════════════════════════════════════════════════════════════════════════

_FIRST_NAMES = ["Alice", "Bob", "Charlie", "Diana", "Eve", "Frank", "Grace",
                "Heidi", "Ivan", "Judy", "Karl", "Laura", "Mallory", "Nia"]

_LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
               "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez"]

_PRODUCT_NAMES = [
    "Laptop Pro", "Wireless Mouse", "USB-C Hub", "4K Monitor",
    "Mechanical Keyboard", "Noise-Cancelling Headphones", "Webcam HD",
    "External SSD 1TB", "Smart Watch", "Bluetooth Speaker",
    "Desk Lamp LED", "Ergonomic Chair", "Standing Desk", "Cable Organizer",
]

_CATEGORIES = ["Electronics", "Accessories", "Furniture", "Audio", "Office"]


# ═══════════════════════════════════════════════════════════════════════════════
#  Universal Seeder
# ═══════════════════════════════════════════════════════════════════════════════


class UniversalSeeder:
    """
    Creates sample tables and fake data in any supported database.

    Tables created:
        - users(id, name, email, age, joined_at)
        - products(id, name, category, price, stock)
        - orders(id, user_id, product_id, quantity, total, ordered_at)

    Works with any BaseConnectionManager (SQLite, Postgres, MySQL).
    """

    def __init__(self, connection: BaseConnectionManager) -> None:
        self.connection = connection

    # ── Public API ────────────────────────────────────────────────────────────

    def seed(self) -> None:
        """Create all tables and insert fake data."""
        self._create_tables()
        self._seed_users(8)
        self._seed_products(10)
        self._seed_orders(12)

    def reset(self) -> None:
        """Drop all tables and re-seed from scratch."""
        self._drop_tables()
        self.seed()

    # ── Schema (DDL) — DB-aware ──────────────────────────────────────────────

    def _detect_db_type(self) -> str:
        """Return 'sqlite', 'postgres', or 'mysql' based on connection class."""
        name = type(self.connection).__name__.lower()
        if "postgres" in name:
            return "postgres"
        if "mysql" in name:
            return "mysql"
        return "sqlite"

    def _pk_autoincrement(self) -> str:
        """Return the right auto-increment PK syntax for this DB."""
        db = self._detect_db_type()
        if db == "postgres":
            return "id SERIAL PRIMARY KEY"
        if db == "mysql":
            return "id INT AUTO_INCREMENT PRIMARY KEY"
        # SQLite
        return "id INTEGER PRIMARY KEY"

    def _create_tables(self) -> None:
        """Create users, products, orders tables with DB-appropriate DDL."""
        pk = self._pk_autoincrement()
        with self.connection.cursor() as cur:
            # Users
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS users (
                    {pk},
                    name        TEXT NOT NULL,
                    email       TEXT NOT NULL UNIQUE,
                    age         INTEGER,
                    joined_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Products
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS products (
                    {pk},
                    name        TEXT NOT NULL,
                    category    TEXT NOT NULL,
                    price       REAL NOT NULL,
                    stock       INTEGER DEFAULT 0
                )
            """)
            # Orders
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS orders (
                    {pk},
                    user_id     INTEGER NOT NULL,
                    product_id  INTEGER NOT NULL,
                    quantity    INTEGER NOT NULL,
                    total       REAL NOT NULL,
                    ordered_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def _drop_tables(self) -> None:
        """Drop all seeded tables (order respects FKs)."""
        with self.connection.cursor() as cur:
            for table in ("orders", "products", "users"):
                cur.execute(f"DROP TABLE IF EXISTS {table}")

    # ── Data Seeding ──────────────────────────────────────────────────────────

    def _ph(self, n: int) -> str:
        """Return *n* placeholders appropriate for this DB driver."""
        db = self._detect_db_type()
        if db == "postgres":
            return ", ".join(f"%s" for _ in range(n))  # psycopg2 uses %s
        if db == "mysql":
            return ", ".join("%s" for _ in range(n))
        # SQLite uses ?
        return ", ".join("?" for _ in range(n))

    def _seed_users(self, count: int) -> None:
        """Insert *count* fake users."""
        rows: List[tuple] = []
        used_emails = set()
        for i in range(count):
            first = random.choice(_FIRST_NAMES)
            last = random.choice(_LAST_NAMES)
            name = f"{first} {last}"
            email = f"{first.lower()}.{last.lower()}{i}@example.com"
            while email in used_emails:
                email = f"{first.lower()}.{last.lower()}{i}{random.randint(1,99)}@example.com"
            used_emails.add(email)
            age = random.randint(18, 65)
            days_ago = random.randint(0, 365)
            joined = (datetime.now() - timedelta(days=days_ago)).isoformat()
            rows.append((name, email, age, joined))

        ph = self._ph(4)
        with self.connection.cursor() as cur:
            cur.executemany(
                f"INSERT INTO users (name, email, age, joined_at) VALUES ({ph})",
                rows,
            )

    def _seed_products(self, count: int) -> None:
        """Insert *count* fake products."""
        rows: List[tuple] = []
        used_names = set()
        for i in range(count):
            base = random.choice(_PRODUCT_NAMES)
            name = f"{base} {i+1}" if base in used_names else base
            used_names.add(base)
            category = random.choice(_CATEGORIES)
            price = round(random.uniform(9.99, 999.99), 2)
            stock = random.randint(0, 250)
            rows.append((name, category, price, stock))

        ph = self._ph(4)
        with self.connection.cursor() as cur:
            cur.executemany(
                f"INSERT INTO products (name, category, price, stock) VALUES ({ph})",
                rows,
            )

    def _seed_orders(self, count: int) -> None:
        """Insert *count* fake orders linking users ↔ products."""
        with self.connection.cursor() as cur:
            cur.execute("SELECT id FROM users")
            user_ids = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT id, price FROM products")
            products = cur.fetchall()

        if not user_ids or not products:
            return

        rows: List[tuple] = []
        for _ in range(count):
            user_id = random.choice(user_ids)
            prod_id, price = random.choice(products)
            qty = random.randint(1, 5)
            total = round(price * qty, 2)
            days_ago = random.randint(0, 180)
            ordered = (datetime.now() - timedelta(days=days_ago)).isoformat()
            rows.append((user_id, prod_id, qty, total, ordered))

        ph = self._ph(5)
        with self.connection.cursor() as cur:
            cur.executemany(
                f"INSERT INTO orders (user_id, product_id, quantity, total, ordered_at) "
                f"VALUES ({ph})",
                rows,
            )
