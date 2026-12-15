"""Pure deterministic authentication, Argon2id hashing, and RFC 6238 TOTP primitives."""

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
WHITESPACE_OR_HYPHEN = re.compile(r"[\s-]+")

RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
RECOVERY_CODE_COUNT = 8
SESSION_TTL_HOURS = 24

_PASSWORD_HASHER = PasswordHasher()


def normalize_email(raw_email: str) -> str:
    """Normalize an email address to lowercase and validate basic syntax."""
    cleaned = raw_email.strip().lower()
    if len(cleaned) < 3 or len(cleaned) > 254 or not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


def validate_password_strength(password: str) -> str:
    """Enforce password length and non-blank content rules."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    if not password.strip():
        raise ValueError("Password must not consist solely of whitespace.")
    return password


def hash_password(password: str) -> str:
    """Validate and hash a plaintext password using Argon2id."""
    validated = validate_password_strength(password)
    return _PASSWORD_HASHER.hash(validated)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    """Generate a cryptographically random URL-safe bearer token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return the hex-encoded SHA-256 digest of a session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def compute_session_expiry(
    now: datetime | None = None,
    ttl_hours: int = SESSION_TTL_HOURS,
) -> datetime:
    """Compute a UTC session expiration timestamp."""
    base = now if now is not None else datetime.now(UTC)
    return base + timedelta(hours=ttl_hours)


def generate_totp_secret() -> str:
    """Generate a random RFC 6238 Base32 TOTP secret."""
    return pyotp.random_base32()


def build_totp_uri(secret: str, email: str, issuer: str = "app") -> str:
    """Build a standard `otpauth://totp/...` provisioning URI for QR codes."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def normalize_totp_code(raw_code: str) -> str:
    """Strip spaces/hyphens and validate a 6-digit numeric TOTP code."""
    cleaned = WHITESPACE_OR_HYPHEN.sub("", raw_code)
    if len(cleaned) != 6 or not cleaned.isdigit():
        raise ValueError("TOTP code must be a 6-digit number.")
    return cleaned


def verify_totp_code(
    secret: str,
    raw_code: str,
    for_time: datetime | None = None,
) -> bool:
    """Verify a 6-digit TOTP code against a Base32 secret (`valid_window=1`)."""
    cleaned = normalize_totp_code(raw_code)
    totp = pyotp.TOTP(secret)
    if for_time is not None:
        return bool(totp.verify(cleaned, for_time=for_time, valid_window=1))
    return bool(totp.verify(cleaned, valid_window=1))


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> list[str]:
    """Generate unique human-readable `XXXX-XXXX` single-use recovery codes."""
    codes: list[str] = []
    seen: set[str] = set()
    while len(codes) < count:
        left = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
        right = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
        formatted = f"{left}-{right}"
        if formatted not in seen:
            seen.add(formatted)
            codes.append(formatted)
    return codes


def normalize_recovery_code(raw_code: str) -> str:
    """Normalize a user-entered recovery code by stripping hyphens/spaces and uppercasing."""
    cleaned = WHITESPACE_OR_HYPHEN.sub("", raw_code).upper()
    if not cleaned:
        raise ValueError("Recovery code must not be blank.")
    return cleaned


def hash_recovery_code(raw_code: str) -> str:
    """Hash a normalized recovery code with SHA-256 for storage and lookup."""
    normalized = normalize_recovery_code(raw_code)
    return hash_token(normalized)
