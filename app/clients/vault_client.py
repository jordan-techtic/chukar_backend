"""HashiCorp Vault KV client wrapper."""

from __future__ import annotations

from typing import Any

import httpx

from app.exceptions.domain import SecretsRetrievalError


class VaultClient:
    """Read secrets from Vault KV v2."""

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

    def _get_client(self) -> httpx.Client:
        """Return HTTP client for Vault API calls."""
        if self._client is not None:
            return self._client
        return httpx.Client(timeout=self._timeout_seconds)

    def fetch_secret_data(self, secret_path: str) -> dict[str, Any]:
        """
        Load key/value data from a Vault KV v2 path.

        Args:
            secret_path: API path such as ``secret/data/marketing-cal/app``.

        Raises:
            SecretsRetrievalError: On HTTP or parse errors.
        """
        path = secret_path.lstrip("/")
        url = f"{self._vault_addr}/v1/{path}"
        headers = {"X-Vault-Token": self._vault_token}
        client = self._get_client()
        own_client = self._client is None
        try:
            response = client.get(url, headers=headers)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise SecretsRetrievalError(
                message="Failed to retrieve secrets from HashiCorp Vault.",
                code="VAULT_RETRIEVAL_ERROR",
            ) from exc
        finally:
            if own_client:
                client.close()
        data = payload.get("data", {}).get("data")
        if not isinstance(data, dict):
            raise SecretsRetrievalError(
                message="Vault secret response did not include data.data object.",
                code="VAULT_INVALID_RESPONSE",
            )
        return data