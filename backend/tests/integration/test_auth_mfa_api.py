"""Integration tests for Argon2id auth, TOTP MFA enrollment/verification, and recovery codes."""

from collections.abc import Callable

import pyotp
from fastapi.testclient import TestClient

EnrollMfaFn = Callable[..., tuple[dict[str, str], str, list[str]]]


def test_unauthenticated_and_pre_mfa_access_rejected(
    migrated_client: TestClient,
) -> None:
    """`/api/v1/items` returns 401 without a valid token and 403 before MFA verification."""
    assert migrated_client.get("/api/v1/items").status_code == 401
    assert (
        migrated_client.get(
            "/api/v1/items",
            headers={"Authorization": "Bearer invalid-token"},
        ).status_code
        == 401
    )

    reg = migrated_client.post(
        "/api/v1/auth/register",
        json={"email": "newuser@example.com", "password": "ValidPassword!123"},
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["mfa_verified"] is False
    assert body["user"]["mfa_enabled"] is False

    pre_mfa_headers = {"Authorization": f"Bearer {body['access_token']}"}
    forbidden = migrated_client.get("/api/v1/items", headers=pre_mfa_headers)
    assert forbidden.status_code == 403


def test_full_signup_totp_mfa_logout_and_login_flow(
    migrated_client: TestClient,
) -> None:
    """Verify signup, duplicate check, idempotent TOTP setup, logout revocation, and TOTP login."""
    reg = migrated_client.post(
        "/api/v1/auth/register",
        json={"email": "  Demo@Example.com ", "password": "StrongPassword!99"},
    )
    assert reg.status_code == 201
    reg_token = reg.json()["access_token"]
    reg_headers = {"Authorization": f"Bearer {reg_token}"}

    # Duplicate email registration is rejected with 409 Conflict.
    dup = migrated_client.post(
        "/api/v1/auth/register",
        json={"email": "demo@example.com", "password": "StrongPassword!99"},
    )
    assert dup.status_code == 409

    # MFA setup is idempotent across repeated mounts unless regenerate=true.
    setup_one = migrated_client.post("/api/v1/auth/mfa/setup", headers=reg_headers)
    setup_two = migrated_client.post("/api/v1/auth/mfa/setup", headers=reg_headers)
    assert setup_one.status_code == 200
    assert setup_one.json()["secret"] == setup_two.json()["secret"]
    secret = setup_one.json()["secret"]

    # Wrong 6-digit code fails with 401.
    valid_code = pyotp.TOTP(secret).now()
    wrong_code = "000000" if valid_code != "000000" else "999999"
    bad_enable = migrated_client.post(
        "/api/v1/auth/mfa/enable",
        headers=reg_headers,
        json={"code": wrong_code},
    )
    assert bad_enable.status_code == 401

    # Correct TOTP code enables MFA, upgrades session, and returns 8 recovery codes.
    enabled = migrated_client.post(
        "/api/v1/auth/mfa/enable",
        headers=reg_headers,
        json={"code": valid_code},
    )
    assert enabled.status_code == 200
    enabled_body = enabled.json()
    assert len(enabled_body["recovery_codes"]) == 8
    assert enabled_body["session"]["mfa_verified"] is True
    assert enabled_body["session"]["user"]["mfa_enabled"] is True

    # CRUD is now unlocked.
    assert migrated_client.get("/api/v1/items", headers=reg_headers).status_code == 200

    # Logout immediately revokes the session token server-side.
    logged_out = migrated_client.post("/api/v1/auth/logout", headers=reg_headers)
    assert logged_out.status_code == 204
    assert migrated_client.get("/api/v1/auth/me", headers=reg_headers).status_code == 401
    assert migrated_client.get("/api/v1/items", headers=reg_headers).status_code == 401

    # Wrong password returns 401.
    bad_login = migrated_client.post(
        "/api/v1/auth/login",
        json={"email": "demo@example.com", "password": "WrongPassword!00"},
    )
    assert bad_login.status_code == 401

    # Correct password issues a pre-MFA session (403 on CRUD until /mfa/verify).
    login_resp = migrated_client.post(
        "/api/v1/auth/login",
        json={"email": "demo@example.com", "password": "StrongPassword!99"},
    )
    assert login_resp.status_code == 200
    login_body = login_resp.json()
    assert login_body["mfa_verified"] is False
    login_headers = {"Authorization": f"Bearer {login_body['access_token']}"}
    assert migrated_client.get("/api/v1/items", headers=login_headers).status_code == 403

    # Completing second-factor TOTP unlocks CRUD.
    verified = migrated_client.post(
        "/api/v1/auth/mfa/verify",
        headers=login_headers,
        json={"code": pyotp.TOTP(secret).now()},
    )
    assert verified.status_code == 200
    assert verified.json()["mfa_verified"] is True
    assert migrated_client.get("/api/v1/items", headers=login_headers).status_code == 200


def test_single_use_recovery_code_login_and_replay_prevention(
    migrated_client: TestClient,
    enroll_mfa_user: EnrollMfaFn,
) -> None:
    """A backup recovery code unlocks a login session once and cannot be replayed."""
    _headers, _secret, recovery_codes = enroll_mfa_user(
        email="recover@example.com",
        password="StrongPassword!99",
    )
    first_code = recovery_codes[0]
    second_code = recovery_codes[1]

    # First login recovered using lowercase unhyphenated form of `first_code`.
    login_one = migrated_client.post(
        "/api/v1/auth/login",
        json={"email": "recover@example.com", "password": "StrongPassword!99"},
    )
    headers_one = {"Authorization": f"Bearer {login_one.json()['access_token']}"}
    recovered_one = migrated_client.post(
        "/api/v1/auth/mfa/recover",
        headers=headers_one,
        json={"recovery_code": first_code.replace("-", "").lower()},
    )
    assert recovered_one.status_code == 200
    assert recovered_one.json()["mfa_verified"] is True
    assert migrated_client.get("/api/v1/items", headers=headers_one).status_code == 200

    # Second login replaying `first_code` is rejected with 401, while `second_code` succeeds.
    login_two = migrated_client.post(
        "/api/v1/auth/login",
        json={"email": "recover@example.com", "password": "StrongPassword!99"},
    )
    headers_two = {"Authorization": f"Bearer {login_two.json()['access_token']}"}
    replay = migrated_client.post(
        "/api/v1/auth/mfa/recover",
        headers=headers_two,
        json={"recovery_code": first_code},
    )
    assert replay.status_code == 401
    assert migrated_client.get("/api/v1/items", headers=headers_two).status_code == 403

    recovered_two = migrated_client.post(
        "/api/v1/auth/mfa/recover",
        headers=headers_two,
        json={"recovery_code": second_code},
    )
    assert recovered_two.status_code == 200
    assert migrated_client.get("/api/v1/items", headers=headers_two).status_code == 200
