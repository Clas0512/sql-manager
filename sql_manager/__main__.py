"""
Entry point for ``python -m sql_manager`` and the ``sql-manager`` console script.
"""

from sql_manager.app import Application


def main() -> None:
    """Create the application and start the interactive loop."""
    app = Application()
    app.run()


if __name__ == "__main__":
    main()
