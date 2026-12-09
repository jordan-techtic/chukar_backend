#!/usr/bin/env python3
"""Verify application secrets can be loaded from the configured provider."""

from __future__ import annotations

import sys

from app.core.config import get_settings
from app.services.secrets_service import SecretsService


def main() -> int:
    """Load settings and report secrets manager connectivity."""
    get_settings.cache_clear()
    settings = get_settings()
    service = SecretsService(settings)
    reachable = service.verify_connectivity()
    if not reachable:
        print(
            f"Secrets manager '{settings.secret_manager_type}' is not reachable or misconfigured.",
            file=sys.stderr,
        )
        return 1
    print(f"Secrets manager '{settings.secret_manager_type}' loaded successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())