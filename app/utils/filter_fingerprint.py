"""Helpers for marketing calendar advance filter presets."""

import hashlib
import json
import uuid


def compute_filter_fingerprint(
    *,
    category_ids: list[uuid.UUID],
    type_ids: list[uuid.UUID],
    email: str,
) -> str:
    """Return a stable SHA-256 fingerprint for a user's filter combination."""
    payload = {
        "categories": sorted(str(value) for value in category_ids),
        "types": sorted(str(value) for value in type_ids),
        "email": email.strip().lower(),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def serialize_id_list(ids: list[uuid.UUID]) -> str:
    """Serialize UUID list for storage."""
    return json.dumps([str(value) for value in ids], separators=(",", ":"))