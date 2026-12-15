"""Pydantic v2 request and response contracts (single source of truth)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["ok"] = Field(default="ok", description="Service health status.")
    service: str = Field(default="app", description="Application identifier.")
    version: str = Field(default="0.1.0", description="API semantic version.")


class RegisterRequest(BaseModel):
    """Payload for registering a new user account."""

    email: str = Field(
        ...,
        min_length=3,
        max_length=254,
        description="User email address.",
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Account password (minimum 8 characters).",
    )


class LoginRequest(BaseModel):
    """Payload for authenticating with email and password."""

    email: str = Field(
        ...,
        min_length=3,
        max_length=254,
        description="User email address.",
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Account password.",
    )


class UserResponse(BaseModel):
    """Public user profile representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique user identifier.")
    email: str = Field(..., description="Normalized user email address.")
    mfa_enabled: bool = Field(
        ...,
        description="Whether TOTP multi-factor authentication is enabled.",
    )
    created_at: datetime = Field(..., description="UTC account creation timestamp.")


class StoredUser(BaseModel):
    """Internal user record including credential fields (never serialized over HTTP)."""

    id: int
    email: str
    password_hash: str
    totp_secret: str | None
    mfa_enabled: bool
    created_at: datetime

    def to_public(self) -> UserResponse:
        """Project to public `UserResponse` stripping secrets."""
        return UserResponse(
            id=self.id,
            email=self.email,
            mfa_enabled=self.mfa_enabled,
            created_at=self.created_at,
        )


class AuthSessionResponse(BaseModel):
    """Authenticated session response returned on register, login, or MFA verification."""

    access_token: str = Field(..., description="Opaque bearer session token.")
    token_type: Literal["bearer"] = Field(
        default="bearer",
        description="HTTP Authorization scheme.",
    )
    mfa_verified: bool = Field(
        ...,
        description="Whether this session has completed second-factor verification.",
    )
    expires_at: datetime = Field(..., description="UTC session expiration timestamp.")
    user: UserResponse = Field(..., description="Authenticated user profile.")


class ActiveSession(BaseModel):
    """Internal repository boundary representation of a validated session."""

    session_id: int = Field(..., description="Database session row identifier.")
    mfa_verified: bool = Field(..., description="Session MFA verification state.")
    expires_at: datetime = Field(..., description="UTC session expiration timestamp.")
    user: UserResponse = Field(..., description="Authenticated user profile.")


class MfaSetupResponse(BaseModel):
    """TOTP provisioning secret and `otpauth://` URI for QR code enrollment."""

    secret: str = Field(..., description="Base32 RFC 6238 TOTP shared secret.")
    otpauth_uri: str = Field(
        ...,
        description="Standard `otpauth://totp/...` URI for authenticator apps.",
    )


class MfaVerifyRequest(BaseModel):
    """Payload containing a 6-digit TOTP code from an authenticator app."""

    code: str = Field(
        ...,
        min_length=6,
        max_length=12,
        description="6-digit TOTP verification code.",
    )


class MfaEnableResponse(BaseModel):
    """Response returned when TOTP MFA is enabled, including one-time recovery codes."""

    session: AuthSessionResponse = Field(
        ...,
        description="Upgraded MFA-verified session.",
    )
    recovery_codes: list[str] = Field(
        ...,
        description="Single-use backup recovery codes shown once at enrollment.",
    )


class MfaRecoveryRequest(BaseModel):
    """Payload for completing second-factor login using a backup recovery code."""

    recovery_code: str = Field(
        ...,
        min_length=4,
        max_length=32,
        description="Single-use backup recovery code (e.g. XXXX-XXXX).",
    )


class ItemCreate(BaseModel):
    """Payload for creating a new item."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Short item title.",
    )
    description: str = Field(
        default="",
        max_length=1000,
        description="Optional item description.",
    )
    completed: bool = Field(
        default=False,
        description="Whether the item is completed.",
    )


class ItemUpdate(BaseModel):
    """Payload for partially updating an existing item."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Updated item title.",
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Updated item description.",
    )
    completed: bool | None = Field(
        default=None,
        description="Updated completion status.",
    )


class ItemResponse(BaseModel):
    """Persisted item representation returned by API and repository boundaries."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Unique item identifier.")
    owner_id: int = Field(..., description="Owning user identifier.")
    title: str = Field(..., description="Short item title.")
    description: str = Field(..., description="Optional item description.")
    completed: bool = Field(..., description="Whether the item is completed.")
    created_at: datetime = Field(..., description="UTC creation timestamp.")
    updated_at: datetime = Field(..., description="UTC last-modified timestamp.")
