"""Tests for webhook signing, verification, retries, and delivery logging."""

import pytest
import time
import json
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock, MagicMock

from app.services.webhooks import (
    generate_webhook_secret,
    hash_webhook_secret,
    sign_webhook_payload,
    create_webhook_headers,
    verify_webhook_signature,
    deliver_webhook,
    attempt_delivery,
    MAX_RETRIES,
    RETRY_DELAYS,
)
from app.models import OrgWebhook, WebhookDelivery


class TestWebhookSecrets:
    """Tests for webhook secret generation and hashing."""

    def test_generate_webhook_secret_format(self):
        """Secret should start with whsec_ prefix."""
        secret = generate_webhook_secret()
        assert secret.startswith("whsec_")
        assert len(secret) > 20

    def test_generate_webhook_secret_unique(self):
        """Each generated secret should be unique."""
        secrets = [generate_webhook_secret() for _ in range(10)]
        assert len(set(secrets)) == 10

    def test_hash_webhook_secret_deterministic(self):
        """Same secret should produce same hash."""
        secret = generate_webhook_secret()
        hash1 = hash_webhook_secret(secret)
        hash2 = hash_webhook_secret(secret)
        assert hash1 == hash2

    def test_hash_webhook_secret_different_inputs(self):
        """Different secrets should produce different hashes."""
        secret1 = generate_webhook_secret()
        secret2 = generate_webhook_secret()
        assert hash_webhook_secret(secret1) != hash_webhook_secret(secret2)


class TestWebhookSigning:
    """Tests for HMAC-SHA256 webhook signing."""

    def test_sign_webhook_payload_format(self):
        """Signature should be a hex string."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = int(time.time())
        
        signature = sign_webhook_payload(payload, secret, timestamp)
        
        assert len(signature) == 64  # SHA256 hex is 64 chars
        assert all(c in '0123456789abcdef' for c in signature)

    def test_sign_webhook_payload_deterministic(self):
        """Same inputs should produce same signature."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = 1700000000
        
        sig1 = sign_webhook_payload(payload, secret, timestamp)
        sig2 = sign_webhook_payload(payload, secret, timestamp)
        
        assert sig1 == sig2

    def test_sign_webhook_payload_different_timestamp(self):
        """Different timestamp should produce different signature."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        
        sig1 = sign_webhook_payload(payload, secret, 1700000000)
        sig2 = sign_webhook_payload(payload, secret, 1700000001)
        
        assert sig1 != sig2

    def test_sign_webhook_payload_different_secret(self):
        """Different secret should produce different signature."""
        payload = '{"event": "test"}'
        timestamp = 1700000000
        
        sig1 = sign_webhook_payload(payload, "whsec_secret1", timestamp)
        sig2 = sign_webhook_payload(payload, "whsec_secret2", timestamp)
        
        assert sig1 != sig2


class TestWebhookHeaders:
    """Tests for webhook delivery headers."""

    def test_create_webhook_headers_format(self):
        """Headers should include signature and content type."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        
        headers = create_webhook_headers(payload, secret)
        
        assert headers["Content-Type"] == "application/json"
        assert "X-Webhook-Signature" in headers
        assert "X-Webhook-ID" in headers

    def test_create_webhook_headers_signature_format(self):
        """Signature header should have t= and v1= parts."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        
        headers = create_webhook_headers(payload, secret)
        sig_header = headers["X-Webhook-Signature"]
        
        assert sig_header.startswith("t=")
        assert ",v1=" in sig_header

    def test_webhook_id_is_uuid(self):
        """X-Webhook-ID should be a valid UUID format."""
        import uuid
        
        headers = create_webhook_headers('{}', "secret")
        webhook_id = headers["X-Webhook-ID"]
        
        # Should not raise
        uuid.UUID(webhook_id)


class TestWebhookVerification:
    """Tests for webhook signature verification."""

    def test_verify_valid_signature(self):
        """Valid signature should pass verification."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = int(time.time())
        
        signature = sign_webhook_payload(payload, secret, timestamp)
        sig_header = f"t={timestamp},v1={signature}"
        
        assert verify_webhook_signature(payload, sig_header, secret) is True

    def test_verify_invalid_signature(self):
        """Invalid signature should fail verification."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = int(time.time())
        
        sig_header = f"t={timestamp},v1=invalid_signature"
        
        assert verify_webhook_signature(payload, sig_header, secret) is False

    def test_verify_wrong_secret(self):
        """Signature with wrong secret should fail verification."""
        payload = '{"event": "test"}'
        timestamp = int(time.time())
        
        signature = sign_webhook_payload(payload, "whsec_correct", timestamp)
        sig_header = f"t={timestamp},v1={signature}"
        
        assert verify_webhook_signature(payload, sig_header, "whsec_wrong") is False

    def test_verify_expired_signature(self):
        """Signature older than tolerance should fail."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = int(time.time()) - 400  # 400 seconds ago (> 5 min default)
        
        signature = sign_webhook_payload(payload, secret, timestamp)
        sig_header = f"t={timestamp},v1={signature}"
        
        assert verify_webhook_signature(payload, sig_header, secret) is False

    def test_verify_custom_tolerance(self):
        """Custom tolerance should be respected."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        timestamp = int(time.time()) - 100  # 100 seconds ago
        
        signature = sign_webhook_payload(payload, secret, timestamp)
        sig_header = f"t={timestamp},v1={signature}"
        
        # Should pass with 200 second tolerance
        assert verify_webhook_signature(payload, sig_header, secret, tolerance_seconds=200) is True
        # Should fail with 50 second tolerance
        assert verify_webhook_signature(payload, sig_header, secret, tolerance_seconds=50) is False

    def test_verify_tampered_payload(self):
        """Signature should fail if payload is modified."""
        original_payload = '{"event": "test"}'
        tampered_payload = '{"event": "hacked"}'
        secret = "whsec_test123"
        timestamp = int(time.time())
        
        signature = sign_webhook_payload(original_payload, secret, timestamp)
        sig_header = f"t={timestamp},v1={signature}"
        
        assert verify_webhook_signature(tampered_payload, sig_header, secret) is False

    def test_verify_malformed_header(self):
        """Malformed signature header should fail gracefully."""
        payload = '{"event": "test"}'
        secret = "whsec_test123"
        
        assert verify_webhook_signature(payload, "invalid", secret) is False
        assert verify_webhook_signature(payload, "t=abc,v1=def", secret) is False
        assert verify_webhook_signature(payload, "", secret) is False


class TestWebhookRetries:
    """Tests for webhook retry configuration."""

    def test_max_retries_configured(self):
        """MAX_RETRIES should be set to 5."""
        assert MAX_RETRIES == 5

    def test_retry_delays_exponential(self):
        """Retry delays should follow exponential backoff pattern."""
        assert len(RETRY_DELAYS) == MAX_RETRIES
        assert RETRY_DELAYS[0] == 0  # Immediate
        assert RETRY_DELAYS[1] == 60  # 1 minute
        assert RETRY_DELAYS[2] == 300  # 5 minutes
        assert RETRY_DELAYS[3] == 1800  # 30 minutes
        assert RETRY_DELAYS[4] == 7200  # 2 hours


class TestWebhookDelivery:
    """Tests for webhook delivery mechanics."""

    @pytest.mark.asyncio
    async def test_deliver_webhook_creates_delivery_record(self):
        """deliver_webhook should create a WebhookDelivery record."""
        import uuid
        
        webhook = MagicMock(spec=OrgWebhook)
        webhook.id = uuid.uuid4()
        webhook.url = "https://example.com/webhook"
        
        mock_db = MagicMock()
        
        with patch("app.services.webhooks.attempt_delivery", new_callable=AsyncMock) as mock_attempt:
            mock_attempt.return_value = True
            
            delivery = await deliver_webhook(
                db=mock_db,
                webhook=webhook,
                event_type="stop.started",
                data={"test": "data"},
                webhook_secret="whsec_test",
            )
        
        assert delivery is not None
        assert delivery.event_type == "stop.started"
        # Before attempt_delivery runs, attempts is 0
        mock_attempt.assert_called_once()
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_attempt_delivery_success(self, db):
        """Successful delivery should mark success=True."""
        # Create a delivery object with actual attributes instead of MagicMock
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = "OK"
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            result = await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        assert result is True
        assert delivery.success is True
        assert delivery.attempts == 1
        assert delivery.response_status == 200

    @pytest.mark.asyncio
    async def test_attempt_delivery_failure(self, db):
        """Failed delivery should not mark success."""
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 500
            mock_response.text = "Internal Server Error"
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            result = await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        assert result is False
        assert delivery.success is False
        assert delivery.attempts == 1
        assert delivery.response_status == 500

    @pytest.mark.asyncio
    async def test_attempt_delivery_timeout(self, db):
        """Timeout should be treated as failure."""
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.post.side_effect = Exception("Connection timeout")
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            result = await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        assert result is False
        assert delivery.success is False
        assert "timeout" in delivery.response_body.lower()


class TestDeliveryLog:
    """Tests for webhook delivery logging."""

    @pytest.mark.asyncio
    async def test_delivery_records_response_status(self, db):
        """Delivery log should record HTTP status code."""
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.text = '{"received": true}'
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        assert delivery.response_status == 201
        assert '{"received": true}' in delivery.response_body

    @pytest.mark.asyncio
    async def test_delivery_records_timestamp(self, db):
        """Delivery log should record attempt timestamp."""
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        before = datetime.now(timezone.utc)
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = "OK"
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        after = datetime.now(timezone.utc)
        assert before <= delivery.last_attempt_at <= after

    @pytest.mark.asyncio
    async def test_delivery_truncates_long_response(self, db):
        """Long responses should be truncated to avoid storage issues."""
        class MockDelivery:
            payload = '{"event": "test"}'
            attempts = 0
            success = False
            response_status = None
            response_body = None
            last_attempt_at = None
        
        delivery = MockDelivery()
        
        # Response body > 10000 chars
        long_response = "x" * 15000
        
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = long_response
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client
            
            mock_db = MagicMock()
            await attempt_delivery(
                db=mock_db,
                delivery=delivery,
                url="https://example.com/webhook",
                secret="whsec_test",
            )
        
        assert len(delivery.response_body) == 10000
