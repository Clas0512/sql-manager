"""Setup configuration for SQL Manager CLI tool."""

from setuptools import setup, find_packages

setup(
    name="sql-manager",
    version="1.0.0",
    description="Interactive CLI tool for managing SQL databases",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "questionary>=2.0.0",
        "rich>=13.0.0",
        "prompt-toolkit>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "sql-manager=sql_manager.__main__:main",
        ],
    },
)
