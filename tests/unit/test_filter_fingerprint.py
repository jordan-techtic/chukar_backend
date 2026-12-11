"""Unit tests for filter fingerprint helper."""

import uuid

from app.utils.filter_fingerprint import compute_filter_fingerprint


def test_compute_filter_fingerprint_stable() -> None:
    """Same inputs produce the same fingerprint."""
    category = uuid.uuid4()
    activity_type = uuid.uuid4()
    first = compute_filter_fingerprint(
        category_ids=[category],
        type_ids=[activity_type],
        email="User@Example.com",
    )
    second = compute_filter_fingerprint(
        category_ids=[category],
        type_ids=[activity_type],
        email="user@example.com",
    )
    assert first == second