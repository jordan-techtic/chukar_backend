#!/usr/bin/env python3
"""Verify PostgreSQL connectivity using application settings."""

import sys

from app.db.session import check_database_connectivity


def main() -> int:
    """Exit 0 when the database accepts a query."""
    if check_database_connectivity():
        print("database=connected")
        return 0
    print("database=unavailable", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())