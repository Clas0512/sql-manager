"""
Database seeder.

Creates the full schema and populates every table with realistic
sample data that exercises every supported column type:

    INTEGER, REAL, TEXT, BOOLEAN (0/1), DATETIME, NULL
"""

from sql_manager.db.auth import ACCOUNTS_DDL, AuthManager
from sql_manager.db.connection import ConnectionManager

# ── Schema DDL ────────────────────────────────────────────────────────────────

_TABLES_DDL: str = """
CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username  TEXT    NOT NULL UNIQUE,
    email     TEXT    NOT NULL UNIQUE,
    age       INTEGER,
    balance   REAL    DEFAULT 0.0,
    is_active BOOLEAN DEFAULT 1,
    joined_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    category_id INTEGER,
    price       REAL    NOT NULL,
    stock       INTEGER DEFAULT 0,
    weight_kg   REAL,
    is_available BOOLEAN DEFAULT 1,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE TABLE IF NOT EXISTS orders (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    quantity     INTEGER NOT NULL,
    total_price  REAL    NOT NULL,
    status       TEXT    DEFAULT 'pending',
    ordered_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    delivered_at DATETIME,
    FOREIGN KEY (user_id)    REFERENCES users(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS reviews (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    rating     INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    comment    TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)    REFERENCES users(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
"""

# ── Seed data ─────────────────────────────────────────────────────────────────

_CATEGORIES = [
    ("Electronics", "Electronic devices and accessories", "2024-01-15 10:30:00"),
    ("Books", "Physical and digital books", "2024-01-15 10:30:00"),
    ("Clothing", "Apparel and fashion accessories", "2024-02-01 09:00:00"),
    ("Home & Garden", "Home improvement and garden supplies", "2024-02-15 14:20:00"),
    ("Sports", "Sports equipment and fitness gear", "2024-03-01 11:45:00"),
]

_USERS = [
    ("alice_wonder", "alice@example.com", 28, 1500.50, 1, "2024-01-20 08:30:00"),
    ("bob_builder", "bob@example.com", 35, 2340.75, 1, "2024-01-22 14:15:00"),
    ("charlie_dev", "charlie@example.com", 22, 890.00, 1, "2024-02-05 10:00:00"),
    ("diana_prince", "diana@example.com", 31, 5200.00, 0, "2024-02-10 16:45:00"),
    ("eve_analyst", "eve@example.com", 27, 175.25, 1, "2024-03-01 09:30:00"),
]

_PRODUCTS = [
    ("Laptop Pro 15",         1, 1299.99,  25, 2.10, 1, "2024-01-20 12:00:00"),
    ("Wireless Mouse",        1,   29.99, 150, 0.08, 1, "2024-01-20 12:00:00"),
    ("USB-C Hub",             1,   49.99,  75, 0.15, 1, "2024-02-01 10:00:00"),
    ("Python Cookbook",        2,   45.99,  60, 0.45, 1, "2024-01-25 09:00:00"),
    ("Data Science Handbook", 2,   39.99,   8, 0.50, 1, "2024-02-01 09:00:00"),
    ("Running Shoes",         3,   89.99,  45, 0.75, 1, "2024-02-10 11:00:00"),
    ("Winter Jacket",         3,  149.99,   3, 1.50, 0, "2024-02-15 13:00:00"),
    ("Garden Toolkit",        4,   59.99,  30, 3.20, 1, "2024-02-20 15:00:00"),
    ("Smart Watch",           1,  299.99,  18, 0.05, 1, "2024-03-01 10:00:00"),
    ("Yoga Mat",              5,   24.99, 100, 1.00, 1, "2024-03-05 08:00:00"),
]

_ORDERS = [
    # (user_id, product_id, qty, total, status, ordered_at, delivered_at)
    (1, 1, 1, 1299.99, "delivered",  "2024-02-01 10:00:00", "2024-02-05 14:00:00"),
    (2, 4, 2,   91.98, "delivered",  "2024-02-10 15:30:00", "2024-02-14 11:00:00"),
    (1, 2, 3,   89.97, "shipped",    "2024-03-01 09:00:00", None),
    (3, 6, 1,   89.99, "pending",    "2024-03-10 12:00:00", None),
    (5, 10, 2,  49.98, "delivered",  "2024-02-20 08:00:00", "2024-02-24 16:00:00"),
    (2, 9, 1,  299.99, "shipped",    "2024-03-05 14:00:00", None),
    (4, 1, 1, 1299.99, "cancelled",  "2024-02-28 11:00:00", None),
    (3, 3, 1,   49.99, "delivered",  "2024-02-15 10:00:00", "2024-02-18 09:00:00"),
]

_REVIEWS = [
    # (user_id, product_id, rating, comment, created_at)
    (1, 1, 5, "Excellent laptop, very fast and lightweight!",     "2024-02-10 10:00:00"),
    (2, 4, 4, "Great recipes, clearly explained.",                "2024-02-20 14:00:00"),
    (5, 10, 5, "Perfect for yoga sessions, excellent grip.",      "2024-03-01 09:00:00"),
    (3, 6, 3, "Decent shoes but sizing runs a bit small.",        "2024-03-12 16:00:00"),
    (1, 2, 4, "Works well, solid battery life.",                  "2024-03-05 11:00:00"),
    (2, 9, 5, "Love this smart watch — packed with features!",    "2024-03-10 13:00:00"),
    (3, 3, 4, "Useful hub with fast data-transfer speeds.",       "2024-02-20 15:00:00"),
    (5, 4, 3, "Good cookbook but a few chapters feel outdated.",   "2024-03-08 10:00:00"),
]

# ── Default accounts (username, password, role) ──────────────────────────────

_DEFAULT_ACCOUNTS = [
    ("admin",       "admin123",      "admin"),
    ("alice_mgr",   "alice_pass",    "editor"),
    ("bob_viewer",  "bob_pass",      "viewer"),
]

# ── Drop order (respects FK constraints) ──────────────────────────────────────

_DROP_ORDER = [
    "reviews", "orders", "products", "users", "categories", "db_accounts",
]


class DatabaseSeeder:
    """Creates and populates the sample database."""

    def __init__(self, connection: ConnectionManager) -> None:
        self.connection = connection

    # ── public API ────────────────────────────────────────────────────────────

    def seed(self) -> None:
        """Create tables and insert all sample rows."""
        self._create_tables()
        self._seed_categories()
        self._seed_users()
        self._seed_products()
        self._seed_orders()
        self._seed_reviews()
        self._seed_accounts()

    def reset(self) -> None:
        """Drop every table, then re-seed from scratch."""
        self._drop_tables()
        self.seed()

    # ── private helpers ───────────────────────────────────────────────────────

    def _create_tables(self) -> None:
        with self.connection.cursor() as cur:
            for ddl in (_TABLES_DDL, ACCOUNTS_DDL):
                for statement in ddl.strip().split(";"):
                    statement = statement.strip()
                    if statement:
                        cur.execute(statement)

    def _drop_tables(self) -> None:
        with self.connection.cursor() as cur:
            for table in _DROP_ORDER:
                cur.execute(f"DROP TABLE IF EXISTS {table}")

    def _seed_categories(self) -> None:
        with self.connection.cursor() as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO categories (name, description, created_at) "
                "VALUES (?, ?, ?)",
                _CATEGORIES,
            )

    def _seed_users(self) -> None:
        with self.connection.cursor() as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO users "
                "(username, email, age, balance, is_active, joined_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                _USERS,
            )

    def _seed_products(self) -> None:
        with self.connection.cursor() as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO products "
                "(name, category_id, price, stock, weight_kg, is_available, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                _PRODUCTS,
            )

    def _seed_orders(self) -> None:
        with self.connection.cursor() as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO orders "
                "(user_id, product_id, quantity, total_price, status, "
                "ordered_at, delivered_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                _ORDERS,
            )

    def _seed_reviews(self) -> None:
        with self.connection.cursor() as cur:
            cur.executemany(
                "INSERT OR IGNORE INTO reviews "
                "(user_id, product_id, rating, comment, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                _REVIEWS,
            )

    def _seed_accounts(self) -> None:
        """Create default database accounts using the AuthManager."""
        auth = AuthManager(self.connection)
        for username, password, role in _DEFAULT_ACCOUNTS:
            if auth.get_account(username) is None:
                auth.create_account(username, password, role)
