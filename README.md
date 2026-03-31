# 🗄️ SQL Manager — Interactive Database CLI

A beautiful, interactive command-line tool for managing SQLite databases.
Navigate menus with **arrow keys**, **mouse clicks**, and **Enter**.
Write SQL with **Tab-completion** for keywords, tables and columns.

---

## ✨ Features

| Feature | Description |
|---|---|
| **📊 Browse Tables** | Paginated table viewer with row counts |
| **🔍 Execute Query** | Free-form SQL with auto-complete (Tab) and history (↑) |
| **📝 Stored Queries** | 12 curated queries covering JOINs, aggregations, subqueries |
| **💡 Suggestions** | Context-aware suggestions generated from your schema |
| **🏗️ Schema Inspector** | Columns, types, constraints, foreign keys, indexes |
| **➕ Insert Record** | Guided column-by-column insertion |
| **✏️ Update Record** | Pick a row, change only the fields you want |
| **🗑️ Delete Record** | Checkbox multi-select deletion with confirmation |
| **🌱 Seed Database** | One-click sample database with 5 tables & 36 rows |

## 🗂️ Project Structure

```
sql_manager/
├── __init__.py          # Package metadata
├── __main__.py          # Entry point (python -m sql_manager)
├── app.py               # Main application orchestrator
├── config.py            # Central configuration
├── db/
│   ├── connection.py    # SQLite connection + transactional cursor
│   ├── inspector.py     # Schema introspection (tables, columns, FKs)
│   ├── executor.py      # Query execution → QueryResult
│   └── seed.py          # DDL + sample data seeder
├── ui/
│   ├── menu.py          # Arrow-key / mouse menus (questionary)
│   ├── display.py       # Rich tables, panels, banners
│   └── prompts.py       # SQL prompt with Tab-completion
└── queries/
    ├── store.py          # Built-in stored queries
    └── suggestions.py    # Schema-driven query suggestions
```

## 📦 Installation

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Install as a CLI command
pip install -e .
```

## 🚀 Usage

```bash
# Run directly
python -m sql_manager

# Or, if installed via pip install -e .
sql-manager
```

On first launch the tool automatically creates and seeds a sample
SQLite database at `data/sample.db`.

## 🧪 Sample Database

The seeded database ships with **5 tables** and **36 rows** that
exercise every common column type:

| Table | Rows | Key Types |
|---|---|---|
| `categories` | 5 | TEXT, DATETIME |
| `users` | 5 | TEXT, INTEGER, REAL, BOOLEAN, DATETIME |
| `products` | 10 | TEXT, INTEGER, REAL, BOOLEAN, DATETIME, FK → categories |
| `orders` | 8 | INTEGER, REAL, TEXT, DATETIME, NULL, FK → users/products |
| `reviews` | 8 | INTEGER, TEXT, DATETIME, CHECK constraint, FK → users/products |

## ⌨️ Controls

| Input | Action |
|---|---|
| `↑` / `↓` | Move through menu items |
| `Enter` | Confirm selection |
| `Mouse click` | Jump to a menu item |
| `Tab` | Trigger auto-completion (in SQL prompt) |
| `↑` (in SQL prompt) | Recall previous query from history |
| `Space` | Toggle checkbox items (delete mode) |
| `Ctrl-C` | Cancel / return to previous menu |

## 📋 Dependencies

| Package | Purpose |
|---|---|
| [questionary](https://github.com/tmbo/questionary) | Arrow-key / mouse selection menus |
| [rich](https://github.com/Textualize/rich) | Beautiful tables, panels and colours |
| [prompt-toolkit](https://github.com/prompt-toolkit/python-prompt-toolkit) | SQL auto-completion, history and mouse support |
| `sqlite3` | Database engine (Python standard library) |

## 🔧 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SQL_MANAGER_DB` | `data/sample.db` | Path to the SQLite database file |