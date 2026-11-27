"""
Password hashing and authentication utilities for NearFix.

Uses industry-standard bcrypt for primary password hashing, with
backwards compatibility for legacy salted SHA-256 and plain-text hashes,
plus automatic re-hashing support on successful login.
"""

import hashlib
import hmac
import bcrypt


def hash_password(password: str) -> str:
    """Hash password using bcrypt with auto-generated salt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def is_bcrypt_hash(stored_hash: str) -> bool:
    """Check if the stored hash matches bcrypt format ($2a$, $2b$, or $2y$)."""
    if not stored_hash:
        return False
    return stored_hash.startswith(("$2a$", "$2b$", "$2y$"))


def needs_rehash(stored_hash: str) -> bool:
    """Return True if stored_hash is using a legacy format that should be upgraded."""
    return not is_bcrypt_hash(stored_hash)


def verify_password(password: str, stored_hash: str) -> bool:
    """
    Verify password against stored hash with legacy fallback.
    Supports bcrypt, legacy salted SHA-256 (salt$digest),
    unsalted SHA-256, and plain-text fallbacks.
    """
    if not stored_hash or not password:
        return False

    # Primary check: bcrypt
    if is_bcrypt_hash(stored_hash):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            return False

    # Legacy check 1: Salted SHA-256 (salt$digest)
    if "$" in stored_hash:
        try:
            salt, digest = stored_hash.split("$", 1)
            computed = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
            return hmac.compare_digest(computed, digest)
        except (ValueError, TypeError):
            return False

    # Legacy check 2: Plain-text fallback
    if hmac.compare_digest(stored_hash, password):
        return True

    # Legacy check 3: Unsalted SHA-256 fallback
    legacy_sha = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if hmac.compare_digest(stored_hash, legacy_sha):
        return True

    return False
