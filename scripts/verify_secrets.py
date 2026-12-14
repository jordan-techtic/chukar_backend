#!/usr/bin/env python3
"""Verify the configured secrets provider is reachable and returns usable keys.

Prints key *names* only, never values. Exit code 1 on failure.
"""

import sys

from app.core.config import load_settings
from app.services.secrets_service import SecretProviderSettings, SecretsService


def main() -> int:
    """Fetch remote secrets, then validate the merged Settings."""
    provider = SecretProviderSettings()
    service = SecretsService(provider)
    if provider.secret_manager_type == "env":
        print("SECRET_MANAGER_TYPE=env: no remote provider configured.")
    else:
        try:
            mapped = service.map_secret_payload(service.fetch_remote_secrets())
        except Exception as exc:  # report and fail
            print(
                f"Secrets provider '{provider.secret_manager_type}' FAILED: {exc}", file=sys.stderr
            )
            return 1
        if not mapped:
            print("Secrets provider returned no recognized keys.", file=sys.stderr)
            return 1
        print(f"Secrets provider '{provider.secret_manager_type}' OK; keys: {sorted(mapped)}")
    try:
        load_settings()
    except Exception as exc:
        print(f"Merged settings FAILED validation: {exc}", file=sys.stderr)
        return 1
    print("Merged settings validated successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
