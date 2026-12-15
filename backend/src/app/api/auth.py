"""Authentication and TOTP Multi-Factor Authentication endpoints (`/api/v1/auth`)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import get_auth_repository, require_authenticated_session
from app.core.auth import (
    build_totp_uri,
    compute_session_expiry,
    generate_recovery_codes,
    generate_session_token,
    generate_totp_secret,
    hash_password,
    hash_recovery_code,
    hash_token,
    normalize_email,
    verify_password,
    verify_totp_code,
)
from app.core.schemas import (
    ActiveSession,
    AuthSessionResponse,
    LoginRequest,
    MfaEnableResponse,
    MfaRecoveryRequest,
    MfaSetupResponse,
    MfaVerifyRequest,
    RegisterRequest,
)
from app.data.protocols import AuthRepository

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

AuthRepoDep = Annotated[AuthRepository, Depends(get_auth_repository)]
SessionPairDep = Annotated[
    tuple[str, ActiveSession],
    Depends(require_authenticated_session),
]


def _to_session_response(raw_token: str, active: ActiveSession) -> AuthSessionResponse:
    """Assemble public `AuthSessionResponse` pairing plaintext token with session state."""
    return AuthSessionResponse(
        access_token=raw_token,
        mfa_verified=active.mfa_verified,
        expires_at=active.expires_at,
        user=active.user,
    )


def _issue_new_session(
    auth_repo: AuthRepository,
    user_id: int,
    mfa_verified: bool = False,
) -> AuthSessionResponse:
    """Generate a fresh bearer token, store its SHA-256 hash, and return response."""
    raw_token = generate_session_token()
    active = auth_repo.create_session(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        mfa_verified=mfa_verified,
        expires_at=compute_session_expiry(),
    )
    return _to_session_response(raw_token, active)


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, auth_repo: AuthRepoDep) -> AuthSessionResponse:
    """Register a new user with Argon2id password hashing and issue a pre-MFA session."""
    try:
        email = normalize_email(payload.email)
        password_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if auth_repo.get_user_by_email(email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = auth_repo.create_user(email=email, password_hash=password_hash)
    return _issue_new_session(auth_repo, user_id=user.id, mfa_verified=False)


@router.post("/login", response_model=AuthSessionResponse)
def login(payload: LoginRequest, auth_repo: AuthRepoDep) -> AuthSessionResponse:
    """Authenticate email + password and issue a pre-MFA session requiring second factor."""
    try:
        email = normalize_email(payload.email)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    stored_user = auth_repo.get_user_by_email(email)
    if stored_user is None or not verify_password(
        payload.password,
        stored_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _issue_new_session(auth_repo, user_id=stored_user.id, mfa_verified=False)


@router.get("/me", response_model=AuthSessionResponse)
def get_current_session(session_pair: SessionPairDep) -> AuthSessionResponse:
    """Return the active user profile and current session MFA state."""
    raw_token, active = session_pair
    return _to_session_response(raw_token, active)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(session_pair: SessionPairDep, auth_repo: AuthRepoDep) -> Response:
    """Revoke the current bearer session server-side."""
    _raw_token, active = session_pair
    auth_repo.delete_session(active.session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def setup_mfa(
    session_pair: SessionPairDep,
    auth_repo: AuthRepoDep,
    regenerate: Annotated[bool, Query(description="Force generating a new secret.")] = False,
) -> MfaSetupResponse:
    """Provision an RFC 6238 TOTP secret and `otpauth://` QR provisioning URI."""
    _raw_token, active = session_pair
    stored_user = auth_repo.get_user_by_id(active.user.id)
    if stored_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if stored_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Multi-factor authentication is already enabled.",
        )

    if stored_user.totp_secret and not regenerate:
        secret = stored_user.totp_secret
    else:
        secret = generate_totp_secret()
        auth_repo.set_pending_totp_secret(stored_user.id, secret)

    return MfaSetupResponse(
        secret=secret,
        otpauth_uri=build_totp_uri(secret=secret, email=stored_user.email),
    )


@router.post("/mfa/enable", response_model=MfaEnableResponse)
def enable_mfa(
    payload: MfaVerifyRequest,
    session_pair: SessionPairDep,
    auth_repo: AuthRepoDep,
) -> MfaEnableResponse:
    """Verify a 6-digit TOTP code, activate MFA, and issue 8 single-use recovery codes."""
    raw_token, active = session_pair
    stored_user = auth_repo.get_user_by_id(active.user.id)
    if stored_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if stored_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Multi-factor authentication is already enabled.",
        )
    if not stored_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run MFA setup before enabling MFA.",
        )

    try:
        is_valid = verify_totp_code(stored_user.totp_secret, payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid 6-digit authenticator code.",
        )

    recovery_codes = generate_recovery_codes()
    code_hashes = [hash_recovery_code(code) for code in recovery_codes]
    upgraded = auth_repo.enable_totp_mfa(
        user_id=stored_user.id,
        recovery_code_hashes=code_hashes,
        session_id=active.session_id,
    )
    return MfaEnableResponse(
        session=_to_session_response(raw_token, upgraded),
        recovery_codes=recovery_codes,
    )


@router.post("/mfa/verify", response_model=AuthSessionResponse)
def verify_mfa(
    payload: MfaVerifyRequest,
    session_pair: SessionPairDep,
    auth_repo: AuthRepoDep,
) -> AuthSessionResponse:
    """Verify a 6-digit TOTP code on an existing account to unlock protected endpoints."""
    raw_token, active = session_pair
    stored_user = auth_repo.get_user_by_id(active.user.id)
    if stored_user is None or not stored_user.mfa_enabled or not stored_user.totp_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Multi-factor authentication is not enabled on this account.",
        )

    try:
        is_valid = verify_totp_code(stored_user.totp_secret, payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid 6-digit authenticator code.",
        )

    upgraded = auth_repo.mark_session_mfa_verified(active.session_id)
    if upgraded is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active.",
        )
    return _to_session_response(raw_token, upgraded)


@router.post("/mfa/recover", response_model=AuthSessionResponse)
def recover_mfa(
    payload: MfaRecoveryRequest,
    session_pair: SessionPairDep,
    auth_repo: AuthRepoDep,
) -> AuthSessionResponse:
    """Consume a single-use backup recovery code to complete second-factor login."""
    raw_token, active = session_pair
    stored_user = auth_repo.get_user_by_id(active.user.id)
    if stored_user is None or not stored_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Multi-factor authentication is not enabled on this account.",
        )

    try:
        code_hash = hash_recovery_code(payload.recovery_code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    upgraded = auth_repo.consume_recovery_code_and_verify_session(
        user_id=stored_user.id,
        code_hash=code_hash,
        session_id=active.session_id,
        now=datetime.now(UTC),
    )
    if upgraded is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or already-used recovery code.",
        )
    return _to_session_response(raw_token, upgraded)
