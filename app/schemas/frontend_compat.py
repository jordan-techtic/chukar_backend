"""Shared optional fields for Figma / frontend screen bindings."""

from pydantic import BaseModel, Field


class FrontendUiFields(BaseModel):
    """Optional cross-screen UI fields (null until backed by domain data)."""

    phone: str | None = Field(
        default=None,
        description="Phone display alias; mirrors phone_number on profile payloads.",
    )
    avatar: str | None = Field(default=None, description="Avatar image URL placeholder.")
    address: str | None = Field(default=None, description="Mailing address placeholder.")
    company: str | None = Field(default=None, description="Company / organization placeholder.")
    link: str | None = Field(
        default=None,
        description="Optional deep link for calendar navigation.",
    )
    profile: str | None = Field(default=None, description="Optional profile/menu label.")
    password: str | None = Field(
        default=None,
        description="Always null from read APIs; passwords are write-only.",
    )