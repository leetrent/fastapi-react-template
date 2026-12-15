"""Protocol interfaces isolating API and CLI layers from persistence details."""

from datetime import datetime
from typing import Protocol

from app.core.schemas import (
    ActiveSession,
    ItemCreate,
    ItemResponse,
    ItemUpdate,
    StoredUser,
    UserResponse,
)


class AuthRepository(Protocol):
    """Persistence contract for users, TOTP MFA credentials, recovery codes, and sessions."""

    def get_user_by_email(self, email: str) -> StoredUser | None:
        """Fetch a user by normalized email address, or `None` when absent."""
        ...

    def get_user_by_id(self, user_id: int) -> StoredUser | None:
        """Fetch a user by primary key, or `None` when absent."""
        ...

    def create_user(self, email: str, password_hash: str) -> UserResponse:
        """Persist a newly registered user account (`mfa_enabled=False`)."""
        ...

    def set_pending_totp_secret(self, user_id: int, secret: str) -> None:
        """Store a provisioned Base32 TOTP secret prior to code confirmation."""
        ...

    def enable_totp_mfa(
        self,
        user_id: int,
        recovery_code_hashes: list[str],
        session_id: int,
    ) -> ActiveSession:
        """Atomically activate TOTP MFA, store recovery code hashes, and verify session."""
        ...

    def create_session(
        self,
        user_id: int,
        token_hash: str,
        mfa_verified: bool,
        expires_at: datetime,
    ) -> ActiveSession:
        """Persist a new user session row and return its active representation."""
        ...

    def get_active_session(
        self,
        token_hash: str,
        now: datetime,
    ) -> ActiveSession | None:
        """Return an unexpired session matching `token_hash`, or `None`."""
        ...

    def mark_session_mfa_verified(self, session_id: int) -> ActiveSession | None:
        """Upgrade an existing session to `mfa_verified=True`."""
        ...

    def consume_recovery_code_and_verify_session(
        self,
        user_id: int,
        code_hash: str,
        session_id: int,
        now: datetime,
    ) -> ActiveSession | None:
        """Consume an unused backup recovery code and upgrade the session atomically."""
        ...

    def delete_session(self, session_id: int) -> None:
        """Revoke and delete a session by primary key."""
        ...


class ItemRepository(Protocol):
    """Persistence contract for user-scoped item CRUD operations."""

    def list_items(self, owner_id: int) -> list[ItemResponse]:
        """Return all persisted items owned by `owner_id` in deterministic order."""
        ...

    def get_item(self, owner_id: int, item_id: int) -> ItemResponse | None:
        """Return a single item owned by `owner_id`, or `None` when absent."""
        ...

    def create_item(self, owner_id: int, payload: ItemCreate) -> ItemResponse:
        """Persist a new item owned by `owner_id` and return its representation."""
        ...

    def update_item(
        self,
        owner_id: int,
        item_id: int,
        payload: ItemUpdate,
    ) -> ItemResponse | None:
        """Apply partial updates to an item owned by `owner_id`, or return `None`."""
        ...

    def delete_item(self, owner_id: int, item_id: int) -> bool:
        """Delete an item owned by `owner_id` and return `True` if deleted."""
        ...
