#!/usr/bin/env python3
"""Verify PostgreSQL connectivity for local and CI checks."""

from app.db.session import verify_database_connectivity


def main() -> None:
    """Exit successfully when the database accepts connections."""
    verify_database_connectivity()
    print("Database connectivity OK")


if __name__ == "__main__":
    main()