"""
Unit tests for bcrypt password hashing, verification, timing protection, and legacy fallbacks.
"""

import hashlib
import pytest
from auth_utils import hash_password, verify_password, is_bcrypt_hash, needs_rehash
import database as db
from models import User


def test_hash_password_produces_bcrypt_hash():
    pwd = "secret_password_123"
    hashed = hash_password(pwd)
    assert is_bcrypt_hash(hashed) is True
    assert needs_rehash(hashed) is False
    assert hashed.startswith(("$2b$", "$2a$"))


def test_verify_password_bcrypt_correct():
    pwd = "my_secure_password"
    hashed = hash_password(pwd)
    assert verify_password(pwd, hashed) is True


def test_verify_password_bcrypt_incorrect():
    pwd = "my_secure_password"
    hashed = hash_password(pwd)
    assert verify_password("wrong_password", hashed) is False


def test_verify_password_empty_or_none():
    assert verify_password("", "some$hash") is False
    assert verify_password("pass", "") is False
    assert verify_password("pass", None) is False


def test_legacy_salted_sha256_verification_and_needs_rehash():
    salt = "1234567890abcdef"
    pwd = "legacy_user_pass"
    digest = hashlib.sha256((salt + pwd).encode("utf-8")).hexdigest()
    legacy_hash = f"{salt}${digest}"

    assert is_bcrypt_hash(legacy_hash) is False
    assert needs_rehash(legacy_hash) is True
    assert verify_password(pwd, legacy_hash) is True
    assert verify_password("wrong_pass", legacy_hash) is False


def test_legacy_plaintext_password_fallback():
    raw_pwd = "legacy_admin_pass"
    assert is_bcrypt_hash(raw_pwd) is False
    assert needs_rehash(raw_pwd) is True
    assert verify_password(raw_pwd, raw_pwd) is True
    assert verify_password("different_pass", raw_pwd) is False


def test_legacy_unsalted_sha256_fallback():
    raw_pwd = "legacy_sha_password"
    legacy_hash = hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest()
    assert is_bcrypt_hash(legacy_hash) is False
    assert needs_rehash(legacy_hash) is True
    assert verify_password(raw_pwd, legacy_hash) is True
    assert verify_password("wrong_pwd", legacy_hash) is False


def test_login_auto_rehashes_legacy_password():
    """Verify that logging in with a legacy salted SHA-256 password automatically upgrades to bcrypt."""
    uname = "test_rehash_user"
    pwd = "rehash_secret_pass"
    salt = "a1b2c3d4e5f60718"
    digest = hashlib.sha256((salt + pwd).encode("utf-8")).hexdigest()
    legacy_hash = f"{salt}${digest}"

    # Insert test user with legacy hash
    db.execute("DELETE FROM users WHERE username=%s", (uname,))
    user_id = db.execute(
        "INSERT INTO users (username, password_hash, role, created_at) VALUES (%s, %s, %s, %s)",
        (uname, legacy_hash, "customer", "2026-01-01T00:00:00"),
    )
    db.execute(
        "INSERT INTO customers (user_id, name, phone, address) VALUES (%s, %s, %s, %s)",
        (user_id, "Rehash Test", "1234567890", "Test St"),
    )

    try:
        # Before login, hash is legacy
        row_before = db.fetch_one("SELECT password_hash FROM users WHERE id=%s", (user_id,))
        assert row_before["password_hash"] == legacy_hash
        assert needs_rehash(row_before["password_hash"]) is True

        # Perform login
        user = User.login(uname, pwd)
        assert user.username == uname

        # After login, hash in database must be bcrypt!
        row_after = db.fetch_one("SELECT password_hash FROM users WHERE id=%s", (user_id,))
        assert is_bcrypt_hash(row_after["password_hash"]) is True
        assert needs_rehash(row_after["password_hash"]) is False
        assert verify_password(pwd, row_after["password_hash"]) is True
    finally:
        db.execute("DELETE FROM users WHERE id=%s", (user_id,))
