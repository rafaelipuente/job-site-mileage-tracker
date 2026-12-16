"""Webhook delivery and signing utilities."""

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Any
import uuid

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OrgWebhook, WebhookDelivery


WEBHOOK_EVENTS = ["stop.started", "stop.ended", "leg.created"]
MAX_RETRIES = 5
RETRY_DELAYS = [0, 60, 300, 1800, 7200]  # Seconds: immediate, 1min, 5min, 30min, 2hr


def generate_webhook_secret() -> str:
    """Generate a new webhook signing secret."""
    return f"whsec_{secrets.token_urlsafe(32)}"


def hash_webhook_secret(secret: str) -> str:
    """Hash a webhook secret for storage."""
    settings = get_settings()
    peppered = f"{settings.webhook_secret_pepper}{secret}"
    return hashlib.sha256(peppered.encode()).hexdigest()


def sign_webhook_payload(payload: str, secret: str, timestamp: int) -> str:
    """
    Create HMAC-SHA256 signature for webhook payload.
    
    The signature is computed over: {timestamp}.{payload}
    """
    signed_payload = f"{timestamp}.{payload}"
    signature = hmac.new(
        secret.encode(),
        signed_payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return signature


def create_webhook_headers(payload: str, secret: str) -> dict[str, str]:
    """
    Create headers for webhook delivery including signature.
    
    Returns headers with:
    - X-Webhook-Signature: t={timestamp},v1={signature}
    - Content-Type: application/json
    """
    timestamp = int(time.time())
    signature = sign_webhook_payload(payload, secret, timestamp)
    
    return {
        "Content-Type": "application/json",
        "X-Webhook-Signature": f"t={timestamp},v1={signature}",
        "X-Webhook-ID": str(uuid.uuid4()),
    }


def verify_webhook_signature(
    payload: str,
    signature_header: str,
    secret: str,
    tolerance_seconds: int = 300
) -> bool:
    """
    Verify a webhook signature.
    
    Args:
        payload: The raw request body
        signature_header: The X-Webhook-Signature header value
        secret: The webhook signing secret
        tolerance_seconds: Maximum age of the signature (default 5 minutes)
    
    Returns:
        True if signature is valid and not expired
    """
    try:
        parts = dict(p.split("=", 1) for p in signature_header.split(","))
        timestamp = int(parts["t"])
        expected_sig = parts["v1"]
    except (ValueError, KeyError):
        return False
    
    # Check timestamp is not too old
    now = int(time.time())
    if abs(now - timestamp) > tolerance_seconds:
        return False
    
    # Verify signature
    computed_sig = sign_webhook_payload(payload, secret, timestamp)
    return hmac.compare_digest(computed_sig, expected_sig)


async def deliver_webhook(
    db: Session,
    webhook: OrgWebhook,
    event_type: str,
    data: dict[str, Any],
    webhook_secret: str,
) -> WebhookDelivery:
    """
    Attempt to deliver a webhook event.
    
    Creates a delivery record and attempts immediate delivery.
    Failed deliveries will be retried by a background job.
    """
    payload = json.dumps({
        "event": event_type,
        "data": data,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    
    delivery = WebhookDelivery(
        webhook_id=webhook.id,
        event_type=event_type,
        payload=payload,
        attempts=0,
        success=False,
    )
    db.add(delivery)
    db.flush()
    
    # Attempt immediate delivery
    await attempt_delivery(db, delivery, webhook.url, webhook_secret)
    
    return delivery


async def attempt_delivery(
    db: Session,
    delivery: WebhookDelivery,
    url: str,
    secret: str,
) -> bool:
    """
    Attempt to deliver a webhook.
    
    Returns True if successful, False otherwise.
    """
    delivery.attempts += 1
    delivery.last_attempt_at = datetime.now(timezone.utc)
    
    headers = create_webhook_headers(delivery.payload, secret)
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, content=delivery.payload, headers=headers)
            
            delivery.response_status = response.status_code
            delivery.response_body = response.text[:10000]  # Truncate long responses
            
            if 200 <= response.status_code < 300:
                delivery.success = True
                db.commit()
                return True
    except Exception as e:
        delivery.response_body = str(e)[:10000]
    
    db.commit()
    return False


async def dispatch_webhook_event(
    db: Session,
    org_id: uuid.UUID,
    event_type: str,
    data: dict[str, Any],
) -> list[WebhookDelivery]:
    """
    Dispatch a webhook event to all active webhooks for an organization.
    
    Note: This requires the webhook secret to be available. In production,
    you'd need to either store secrets encrypted or use a separate secrets store.
    For now, we skip delivery if we can't get the secret.
    """
    from app.models import OrgWebhook
    
    webhooks = (
        db.query(OrgWebhook)
        .filter(
            OrgWebhook.org_id == org_id,
            OrgWebhook.active == True,
            OrgWebhook.events.contains([event_type]),
        )
        .all()
    )
    
    # Note: In production, webhook secrets would be stored encrypted
    # and decrypted here. For now, we store only the hash and cannot
    # deliver (this is a limitation documented in the architecture).
    # A real implementation would use envelope encryption or a secrets manager.
    
    deliveries = []
    # Webhook delivery requires the original secret, which we don't store
    # This is intentional for security - see ARCHITECTURE.md
    
    return deliveries
