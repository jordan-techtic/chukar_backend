"""HashiCorp Vault KV v2 client wrapper (plain HTTP API via httpx)."""

from __future__ import annotations

from typing import Any

import httpx

from app.exceptions.infrastructure import SecretsRetrievalError


class VaultClient:
    """Read key/value data from a Vault KV v2 path."""

    def __init__(
        self,
        *,
        vault_addr: str,
        vault_token: str,
        timeout_seconds: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._vault_addr = vault_addr.rstrip("/")
        self._vault_token = vault_token
        self._timeout_seconds = timeout_seconds
        self._client = client

    def fetch_secret_data(self, secret_path: str) -> dict[str, Any]:
        """Return ``data.data`` from a KV v2 read such as ``secret/data/chukar/app``.

        Raises:
            SecretsRetrievalError: HTTP error, non-JSON body or unexpected shape.
        """
        url = f"{self._vault_addr}/v1/{secret_path.lstrip('/')}"
        client = self._client or httpx.Client(timeout=self._timeout_seconds)
        try:
            response = client.get(url, headers={"X-Vault-Token": self._vault_token})
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise SecretsRetrievalError(
                f"Failed to retrieve secrets from HashiCorp Vault ({type(exc).__name__}).",
                code="VAULT_RETRIEVAL_ERROR",
            ) from exc
        finally:
            if self._client is None:
                client.close()
        data = payload.get("data", {}).get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise SecretsRetrievalError(
                "Vault response did not include a data.data object (is this a KV v2 path?).",
                code="VAULT_INVALID_RESPONSE",
            )
        return data
