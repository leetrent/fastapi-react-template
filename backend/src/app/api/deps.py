"""FastAPI dependency providers for persistence protocols and bearer authentication."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.auth import hash_token
from app.core.schemas import ActiveSession, UserResponse
from app.data.db import session_scope
from app.data.protocols import AuthRepository, ItemRepository
from app.data.repositories import SqlAlchemyAuthRepository, SqlAlchemyItemRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_db_session() -> Iterator[Session]:
    """Yield a request-scoped SQLAlchemy session."""
    yield from session_scope()


def get_auth_repository(
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthRepository:
    """Provide an `AuthRepository` implementation backed by SQLAlchemy."""
    return SqlAlchemyAuthRepository(session)


def get_item_repository(
    session: Annotated[Session, Depends(get_db_session)],
) -> ItemRepository:
    """Provide an `ItemRepository` implementation backed by SQLAlchemy."""
    return SqlAlchemyItemRepository(session)


def require_authenticated_session(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth_repo: Annotated[AuthRepository, Depends(get_auth_repository)],
) -> tuple[str, ActiveSession]:
    """Validate bearer token and return `(raw_token, ActiveSession)` (pre-MFA allowed)."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    raw_token = credentials.credentials.strip()
    active = auth_repo.get_active_session(hash_token(raw_token), datetime.now(UTC))
    if active is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return raw_token, active


def require_mfa_verified_user(
    session_pair: Annotated[
        tuple[str, ActiveSession],
        Depends(require_authenticated_session),
    ],
) -> UserResponse:
    """Require an authenticated session that has completed TOTP MFA verification."""
    _raw_token, active = session_pair
    if not active.user.mfa_enabled or not active.mfa_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Multi-factor authentication verification is required.",
        )
    return active.user
