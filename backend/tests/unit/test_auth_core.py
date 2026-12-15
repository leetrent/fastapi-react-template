"""Pure deterministic unit tests for `app.core.auth`."""

from datetime import UTC, datetime, timedelta

import pyotp
import pytest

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
    normalize_totp_code,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)


def test_normalize_email_lowercases_trims_and_rejects_malformed() -> None:
    """Valid emails normalize to trimmed lowercase; invalid formats raise `ValueError`."""
    assert normalize_email("  Alice.Dev@Example.COM ") == "alice.dev@example.com"

    for invalid in ["", "not-an-email", "missing@domain", "@nodomain.com", "a b@c.com"]:
        with pytest.raises(ValueError, match="valid email"):
            normalize_email(invalid)


def test_password_strength_and_argon2id_roundtrip() -> None:
    """Passwords enforce minimum length and verify cleanly via Argon2id."""
    with pytest.raises(ValueError, match="at least 8"):
        validate_password_strength("short7")

    with pytest.raises(ValueError, match="whitespace"):
        validate_password_strength("        ")

    digest = hash_password("CorrectHorseBatteryStaple!42")
    assert digest.startswith("$argon2id$")
    assert verify_password("CorrectHorseBatteryStaple!42", digest) is True
    assert verify_password("WrongPassword!42", digest) is False
    assert verify_password("CorrectHorseBatteryStaple!42", "not-a-valid-hash") is False


def test_totp_provisioning_and_deterministic_rfc6238_verification() -> None:
    """TOTP secrets build standard `otpauth://` URIs and verify 6-digit codes deterministically."""
    secret = generate_totp_secret()
    uri = build_totp_uri(secret=secret, email="user@example.com", issuer="app")
    assert uri.startswith("otpauth://totp/")
    assert "issuer=app" in uri

    fixed_time = datetime(2026, 12, 14, 18, 0, 0, tzinfo=UTC)
    expected_code = pyotp.TOTP(secret).at(fixed_time)

    assert normalize_totp_code(f" {expected_code[:3]}-{expected_code[3:]} ") == expected_code
    assert verify_totp_code(secret, expected_code, for_time=fixed_time) is True
    assert verify_totp_code(secret, "000000", for_time=fixed_time) is (
        expected_code == "000000"
    )

    with pytest.raises(ValueError, match="6-digit"):
        normalize_totp_code("12ab56")


def test_recovery_codes_generation_and_case_insensitive_hashing() -> None:
    """Recovery codes format as 8 unique `XXXX-XXXX` tokens and hash consistently."""
    codes = generate_recovery_codes()
    assert len(codes) == 8
    assert len(set(codes)) == 8
    for code in codes:
        assert len(code) == 9
        assert code[4] == "-"

    sample = codes[0]
    lower_unhyphenated = sample.replace("-", "").lower()
    assert hash_recovery_code(sample) == hash_recovery_code(f"  {lower_unhyphenated}  ")


def test_session_token_hashing_and_expiry_calculation() -> None:
    """Session tokens produce 64-char SHA-256 hex digests and deterministic expiries."""
    raw = generate_session_token()
    digest = hash_token(raw)
    assert len(digest) == 64
    assert digest != raw

    anchor = datetime(2026, 12, 14, 12, 0, 0, tzinfo=UTC)
    assert compute_session_expiry(now=anchor, ttl_hours=24) == anchor + timedelta(hours=24)
