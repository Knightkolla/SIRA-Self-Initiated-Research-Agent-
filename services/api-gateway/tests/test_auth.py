"""
Unit tests for JWT auth utilities (core/auth.py).
No database or network required.
"""
from __future__ import annotations

import time
from datetime import timedelta
from unittest.mock import patch

import pytest
from jose import JWTError

# Patch settings before importing auth so we control the secret
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Provide minimal env vars so Settings can be instantiated
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests")

from core.auth import (
    TokenData,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


# ─────────────────────────────────────────────
# Password hashing
# ─────────────────────────────────────────────
class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        hashed = hash_password("mysecret")
        assert hashed != "mysecret"

    def test_verify_correct_password(self):
        hashed = hash_password("correct")
        assert verify_password("correct", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_same_password_produces_different_hashes(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        # bcrypt salts are random
        assert h1 != h2

    def test_verify_still_works_across_different_hashes(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert verify_password("same", h1) is True
        assert verify_password("same", h2) is True


# ─────────────────────────────────────────────
# JWT token creation and decoding
# ─────────────────────────────────────────────
class TestJWTTokens:
    def _make_token(self, sub="user-123", email="user@example.com", **kwargs):
        return create_access_token({"sub": sub, "email": email}, **kwargs)

    def test_create_and_decode_roundtrip(self):
        token = self._make_token()
        data = decode_access_token(token)
        assert data.sub == "user-123"
        assert data.email == "user@example.com"

    def test_token_is_string(self):
        token = self._make_token()
        assert isinstance(token, str)
        assert len(token) > 0

    def test_expired_token_raises(self):
        token = self._make_token(expires_delta=timedelta(seconds=-1))
        with pytest.raises(JWTError):
            decode_access_token(token)

    def test_tampered_token_raises(self):
        token = self._make_token()
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            decode_access_token(tampered)

    def test_missing_sub_raises(self):
        # Token without 'sub' claim
        from jose import jwt
        from core.config import settings

        payload = {"email": "user@example.com"}
        bad_token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
        with pytest.raises(JWTError):
            decode_access_token(bad_token)

    def test_missing_email_raises(self):
        from jose import jwt
        from core.config import settings

        payload = {"sub": "user-123"}
        bad_token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
        with pytest.raises(JWTError):
            decode_access_token(bad_token)

    def test_custom_expiry_respected(self):
        # Token with 1-hour expiry should decode fine
        token = self._make_token(expires_delta=timedelta(hours=1))
        data = decode_access_token(token)
        assert data.sub == "user-123"

    def test_wrong_secret_raises(self):
        from jose import jwt
        from core.config import settings

        payload = {"sub": "u1", "email": "u@e.com"}
        token = jwt.encode(payload, "wrong-secret", algorithm=settings.JWT_ALGORITHM)
        with pytest.raises(JWTError):
            decode_access_token(token)
