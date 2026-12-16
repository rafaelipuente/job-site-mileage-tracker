"""Tests for API key management."""

import pytest
from unittest.mock import patch

from app.services.api_keys import (
    generate_api_key, hash_api_key, verify_api_key, parse_api_key,
)
from app.models import ApiKeyKind


class TestApiKeyGeneration:
    def test_generate_publishable_live_key(self):
        key, prefix, last4 = generate_api_key(ApiKeyKind.publishable, is_test=False)
        assert key.startswith("pk_live_")
        assert prefix == "pk_live_"
        assert len(last4) == 4
        assert key.endswith(last4)

    def test_generate_publishable_test_key(self):
        key, prefix, last4 = generate_api_key(ApiKeyKind.publishable, is_test=True)
        assert key.startswith("pk_test_")
        assert prefix == "pk_test_"

    def test_generate_secret_live_key(self):
        key, prefix, last4 = generate_api_key(ApiKeyKind.secret, is_test=False)
        assert key.startswith("sk_live_")
        assert prefix == "sk_live_"

    def test_generate_secret_test_key(self):
        key, prefix, last4 = generate_api_key(ApiKeyKind.secret, is_test=True)
        assert key.startswith("sk_test_")
        assert prefix == "sk_test_"

    def test_keys_are_unique(self):
        key1, _, _ = generate_api_key(ApiKeyKind.publishable)
        key2, _, _ = generate_api_key(ApiKeyKind.publishable)
        assert key1 != key2


class TestApiKeyHashing:
    def test_hash_and_verify(self):
        key, _, _ = generate_api_key(ApiKeyKind.secret)
        hashed = hash_api_key(key)
        assert verify_api_key(key, hashed) is True

    def test_wrong_key_fails_verification(self):
        key1, _, _ = generate_api_key(ApiKeyKind.secret)
        key2, _, _ = generate_api_key(ApiKeyKind.secret)
        hashed = hash_api_key(key1)
        assert verify_api_key(key2, hashed) is False

    def test_hash_is_deterministic(self):
        key, _, _ = generate_api_key(ApiKeyKind.secret)
        hash1 = hash_api_key(key)
        hash2 = hash_api_key(key)
        assert hash1 == hash2


class TestApiKeyParsing:
    def test_parse_pk_live(self):
        result = parse_api_key("pk_live_abc123")
        assert result == ("pk_live_", ApiKeyKind.publishable, False)

    def test_parse_pk_test(self):
        result = parse_api_key("pk_test_abc123")
        assert result == ("pk_test_", ApiKeyKind.publishable, True)

    def test_parse_sk_live(self):
        result = parse_api_key("sk_live_abc123")
        assert result == ("sk_live_", ApiKeyKind.secret, False)

    def test_parse_sk_test(self):
        result = parse_api_key("sk_test_abc123")
        assert result == ("sk_test_", ApiKeyKind.secret, True)

    def test_parse_invalid_key(self):
        assert parse_api_key("invalid_key") is None
        assert parse_api_key("") is None
        assert parse_api_key("pk_abc") is None
