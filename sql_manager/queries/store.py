"""
Stored query catalogue.

Ships with a curated set of useful queries that cover joins,
aggregations, filtering, and subqueries so users can explore
the sample database without writing SQL from scratch.
"""

from typing import Dict, List


# ── Built-in stored queries ───────────────────────────────────────────────────
# Kept as an ordered dict so the menu stays predictable.

_BUILTIN: Dict[str, str] = {
    # ── Basic browsing ────────────────────────────────────────────────────
    "List all users": (
        "SELECT * FROM users ORDER BY id"
    ),
    "Active users only": (
        "SELECT id, username, email, age, balance "
        "FROM users WHERE is_active = 1 ORDER BY username"
    ),
    "Products with categories": (
        "SELECT p.id, p.name, c.name AS category, p.price, "
        "p.stock, p.is_available "
        "FROM products p "
        "JOIN categories c ON p.category_id = c.id "
        "ORDER BY c.name, p.name"
    ),
    # ── Aggregations ──────────────────────────────────────────────────────
    "Average rating per product": (
        "SELECT p.name, "
        "ROUND(AVG(r.rating), 1) AS avg_rating, "
        "COUNT(r.id) AS review_count "
        "FROM reviews r "
        "JOIN products p ON r.product_id = p.id "
        "GROUP BY p.id "
        "ORDER BY avg_rating DESC"
    ),
    "Revenue per user": (
        "SELECT u.username, "
        "COUNT(o.id) AS order_count, "
        "ROUND(SUM(o.total_price), 2) AS total_spent "
        "FROM orders o "
        "JOIN users u ON o.user_id = u.id "
        "GROUP BY u.id "
        "ORDER BY total_spent DESC"
    ),
    "Category statistics": (
        "SELECT c.name AS category, "
        "COUNT(p.id) AS products, "
        "ROUND(AVG(p.price), 2) AS avg_price, "
        "SUM(p.stock) AS total_stock "
        "FROM categories c "
        "LEFT JOIN products p ON c.id = p.category_id "
        "GROUP BY c.id "
        "ORDER BY products DESC"
    ),
    # ── Filtering ─────────────────────────────────────────────────────────
    "Low stock products (< 10)": (
        "SELECT name, stock, price "
        "FROM products "
        "WHERE stock < 10 "
        "ORDER BY stock ASC"
    ),
    "Top rated products (≥ 4★)": (
        "SELECT p.name, "
        "ROUND(AVG(r.rating), 1) AS avg_rating, "
        "COUNT(r.id) AS reviews "
        "FROM reviews r "
        "JOIN products p ON r.product_id = p.id "
        "GROUP BY p.id "
        "HAVING avg_rating >= 4 "
        "ORDER BY avg_rating DESC"
    ),
    # ── Joins ─────────────────────────────────────────────────────────────
    "Full order summary": (
        "SELECT o.id AS order_id, u.username, p.name AS product, "
        "o.quantity, o.total_price, o.status, o.ordered_at "
        "FROM orders o "
        "JOIN users u ON o.user_id = u.id "
        "JOIN products p ON o.product_id = p.id "
        "ORDER BY o.ordered_at DESC"
    ),
    "Recent orders (last 10)": (
        "SELECT o.id, u.username, p.name AS product, "
        "o.status, o.ordered_at "
        "FROM orders o "
        "JOIN users u ON o.user_id = u.id "
        "JOIN products p ON o.product_id = p.id "
        "ORDER BY o.ordered_at DESC LIMIT 10"
    ),
    # ── Subqueries / advanced ─────────────────────────────────────────────
    "Users who never ordered": (
        "SELECT u.id, u.username, u.email "
        "FROM users u "
        "LEFT JOIN orders o ON u.id = o.user_id "
        "WHERE o.id IS NULL"
    ),
    # ── User management ────────────────────────────────────────────────────
    "List all accounts": (
        "SELECT id, username, role, is_locked, "
        "failed_attempts, last_login, created_at "
        "FROM db_accounts ORDER BY id"
    ),
    "Locked accounts": (
        "SELECT id, username, role, failed_attempts, created_at "
        "FROM db_accounts WHERE is_locked = 1"
    ),
    "Admin accounts": (
        "SELECT id, username, last_login, created_at "
        "FROM db_accounts WHERE role = 'admin'"
    ),
    # ── Advanced ─────────────────────────────────────────────────────────
    "Delivered orders with delivery time": (
        "SELECT o.id, u.username, p.name AS product, "
        "o.ordered_at, o.delivered_at, "
        "CAST((julianday(o.delivered_at) - julianday(o.ordered_at)) AS INT) "
        "  AS delivery_days "
        "FROM orders o "
        "JOIN users u ON o.user_id = u.id "
        "JOIN products p ON o.product_id = p.id "
        "WHERE o.delivered_at IS NOT NULL "
        "ORDER BY delivery_days DESC"
    ),
}


class QueryStore:
    """Manages the catalogue of stored queries (built-in + user-added)."""

    def __init__(self) -> None:
        self._queries: Dict[str, str] = dict(_BUILTIN)

    @property
    def names(self) -> List[str]:
        """Ordered list of query names."""
        return list(self._queries.keys())

    def get(self, name: str) -> str:
        """Return the SQL for *name*, or an empty string if unknown."""
        return self._queries.get(name, "")

    def add(self, name: str, query: str) -> None:
        """Register a new stored query (overwrites if name exists)."""
        self._queries[name] = query
