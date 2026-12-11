"""Authentication-related schemas."""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Lightweight principal decoded from a local JWT."""

    user_id: uuid.UUID
    token_type: str = "access"
    role: str | None = None