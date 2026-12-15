"""Concrete SQLAlchemy repository implementations conforming to `data/protocols.py`."""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.schemas import (
    ActiveSession,
    ItemCreate,
    ItemResponse,
    ItemUpdate,
    StoredUser,
    UserResponse,
)
from app.data.models import (
    ItemRecord,
    MfaRecoveryCodeRecord,
    UserRecord,
    UserSessionRecord,
)


def _ensure_utc(value: datetime) -> datetime:
    """Attach UTC timezone info when a dialect (such as SQLite) returns naive datetimes."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_user_response(record: UserRecord) -> UserResponse:
    """Convert a `UserRecord` ORM instance into a public `UserResponse`."""
    return UserResponse(
        id=record.id,
        email=record.email,
        mfa_enabled=record.mfa_enabled,
        created_at=_ensure_utc(record.created_at),
    )


def _to_stored_user(record: UserRecord) -> StoredUser:
    """Convert a `UserRecord` ORM instance into an internal `StoredUser`."""
    return StoredUser(
        id=record.id,
        email=record.email,
        password_hash=record.password_hash,
        totp_secret=record.totp_secret,
        mfa_enabled=record.mfa_enabled,
        created_at=_ensure_utc(record.created_at),
    )


def _to_active_session(
    session_record: UserSessionRecord,
    user_record: UserRecord,
) -> ActiveSession:
    """Build an `ActiveSession` contract from joined session and user rows."""
    return ActiveSession(
        session_id=session_record.id,
        mfa_verified=session_record.mfa_verified,
        expires_at=_ensure_utc(session_record.expires_at),
        user=_to_user_response(user_record),
    )


def _to_item_response(record: ItemRecord) -> ItemResponse:
    """Convert an `ItemRecord` ORM instance into a pure `ItemResponse` schema."""
    return ItemResponse(
        id=record.id,
        owner_id=record.owner_id,
        title=record.title,
        description=record.description,
        completed=record.completed,
        created_at=_ensure_utc(record.created_at),
        updated_at=_ensure_utc(record.updated_at),
    )


class SqlAlchemyAuthRepository:
    """SQLAlchemy 2.0 repository implementing `AuthRepository`."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_user_by_email(self, email: str) -> StoredUser | None:
        """Fetch a user by normalized email address."""
        stmt = select(UserRecord).where(UserRecord.email == email)
        record = self._session.scalars(stmt).first()
        return _to_stored_user(record) if record is not None else None

    def get_user_by_id(self, user_id: int) -> StoredUser | None:
        """Fetch a user by primary key."""
        record = self._session.get(UserRecord, user_id)
        return _to_stored_user(record) if record is not None else None

    def create_user(self, email: str, password_hash: str) -> UserResponse:
        """Insert a new user row (`mfa_enabled=False`) and return public profile."""
        now = datetime.now(UTC)
        record = UserRecord(
            email=email,
            password_hash=password_hash,
            totp_secret=None,
            mfa_enabled=False,
            created_at=now,
            updated_at=now,
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return _to_user_response(record)

    def set_pending_totp_secret(self, user_id: int, secret: str) -> None:
        """Persist a newly generated TOTP secret prior to code verification."""
        user = self._session.get(UserRecord, user_id)
        if user is None:
            raise ValueError(f"User {user_id} not found.")
        user.totp_secret = secret
        user.updated_at = datetime.now(UTC)
        self._session.commit()

    def enable_totp_mfa(
        self,
        user_id: int,
        recovery_code_hashes: list[str],
        session_id: int,
    ) -> ActiveSession:
        """Atomically enable MFA, replace recovery codes, and verify current session."""
        now = datetime.now(UTC)
        user = self._session.get(UserRecord, user_id)
        session_record = self._session.get(UserSessionRecord, session_id)
        if user is None or session_record is None:
            raise ValueError("User or session record not found during MFA enrollment.")

        user.mfa_enabled = True
        user.updated_at = now
        session_record.mfa_verified = True

        self._session.execute(
            delete(MfaRecoveryCodeRecord).where(
                MfaRecoveryCodeRecord.user_id == user_id
            )
        )
        for code_hash in recovery_code_hashes:
            self._session.add(
                MfaRecoveryCodeRecord(
                    user_id=user_id,
                    code_hash=code_hash,
                    used_at=None,
                    created_at=now,
                )
            )

        self._session.commit()
        self._session.refresh(user)
        self._session.refresh(session_record)
        return _to_active_session(session_record, user)

    def create_session(
        self,
        user_id: int,
        token_hash: str,
        mfa_verified: bool,
        expires_at: datetime,
    ) -> ActiveSession:
        """Insert a new session row and return its active representation."""
        user = self._session.get(UserRecord, user_id)
        if user is None:
            raise ValueError(f"User {user_id} not found.")

        record = UserSessionRecord(
            user_id=user_id,
            token_hash=token_hash,
            mfa_verified=mfa_verified,
            expires_at=expires_at,
            created_at=datetime.now(UTC),
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return _to_active_session(record, user)

    def get_active_session(
        self,
        token_hash: str,
        now: datetime,
    ) -> ActiveSession | None:
        """Look up an unexpired session by `token_hash`."""
        stmt = (
            select(UserSessionRecord, UserRecord)
            .join(UserRecord, UserSessionRecord.user_id == UserRecord.id)
            .where(UserSessionRecord.token_hash == token_hash)
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return None

        session_record, user_record = row
        if _ensure_utc(session_record.expires_at) <= _ensure_utc(now):
            return None
        return _to_active_session(session_record, user_record)

    def mark_session_mfa_verified(self, session_id: int) -> ActiveSession | None:
        """Upgrade an existing session row to `mfa_verified=True`."""
        session_record = self._session.get(UserSessionRecord, session_id)
        if session_record is None:
            return None
        user = self._session.get(UserRecord, session_record.user_id)
        if user is None:
            return None

        session_record.mfa_verified = True
        self._session.commit()
        self._session.refresh(session_record)
        return _to_active_session(session_record, user)

    def consume_recovery_code_and_verify_session(
        self,
        user_id: int,
        code_hash: str,
        session_id: int,
        now: datetime,
    ) -> ActiveSession | None:
        """Mark a matching unused recovery code as used and upgrade the session."""
        stmt = select(MfaRecoveryCodeRecord).where(
            MfaRecoveryCodeRecord.user_id == user_id,
            MfaRecoveryCodeRecord.code_hash == code_hash,
            MfaRecoveryCodeRecord.used_at.is_(None),
        )
        code_record = self._session.scalars(stmt).first()
        if code_record is None:
            return None

        session_record = self._session.get(UserSessionRecord, session_id)
        user = self._session.get(UserRecord, user_id)
        if session_record is None or user is None:
            return None

        code_record.used_at = _ensure_utc(now)
        session_record.mfa_verified = True
        self._session.commit()
        self._session.refresh(session_record)
        return _to_active_session(session_record, user)

    def delete_session(self, session_id: int) -> None:
        """Delete a session row by primary key if present."""
        session_record = self._session.get(UserSessionRecord, session_id)
        if session_record is not None:
            self._session.delete(session_record)
            self._session.commit()


class SqlAlchemyItemRepository:
    """SQLAlchemy 2.0 repository implementing user-scoped `ItemRepository`."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_items(self, owner_id: int) -> list[ItemResponse]:
        """Return all items belonging to `owner_id` ordered newest-first."""
        stmt = (
            select(ItemRecord)
            .where(ItemRecord.owner_id == owner_id)
            .order_by(ItemRecord.created_at.desc(), ItemRecord.id.desc())
        )
        records = self._session.scalars(stmt).all()
        return [_to_item_response(record) for record in records]

    def get_item(self, owner_id: int, item_id: int) -> ItemResponse | None:
        """Fetch an item owned by `owner_id`, returning `None` if absent or unowned."""
        stmt = select(ItemRecord).where(
            ItemRecord.id == item_id,
            ItemRecord.owner_id == owner_id,
        )
        record = self._session.scalars(stmt).first()
        return _to_item_response(record) if record is not None else None

    def create_item(self, owner_id: int, payload: ItemCreate) -> ItemResponse:
        """Insert a new item row owned by `owner_id` and return its persisted schema."""
        now = datetime.now(UTC)
        record = ItemRecord(
            owner_id=owner_id,
            title=payload.title,
            description=payload.description,
            completed=payload.completed,
            created_at=now,
            updated_at=now,
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return _to_item_response(record)

    def update_item(
        self,
        owner_id: int,
        item_id: int,
        payload: ItemUpdate,
    ) -> ItemResponse | None:
        """Apply partial updates to an existing item owned by `owner_id`."""
        stmt = select(ItemRecord).where(
            ItemRecord.id == item_id,
            ItemRecord.owner_id == owner_id,
        )
        record = self._session.scalars(stmt).first()
        if record is None:
            return None

        if payload.title is not None:
            record.title = payload.title
        if payload.description is not None:
            record.description = payload.description
        if payload.completed is not None:
            record.completed = payload.completed
        record.updated_at = datetime.now(UTC)

        self._session.commit()
        self._session.refresh(record)
        return _to_item_response(record)

    def delete_item(self, owner_id: int, item_id: int) -> bool:
        """Delete an item owned by `owner_id` if present."""
        stmt = select(ItemRecord).where(
            ItemRecord.id == item_id,
            ItemRecord.owner_id == owner_id,
        )
        record = self._session.scalars(stmt).first()
        if record is None:
            return False

        self._session.delete(record)
        self._session.commit()
        return True
