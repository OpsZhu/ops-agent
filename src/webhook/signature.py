"""Webhook Signature Verification - HMAC-based request authentication."""

import hmac
import hashlib
import os
from typing import Optional

from src.utils.logger import get_logger


def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify HMAC-SHA256 signature of webhook payload."""
    if not secret or not signature:
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


def get_webhook_secret() -> Optional[str]:
    """Get webhook signing secret from environment."""
    return os.getenv("WEBHOOK_SIGNING_SECRET", "")


class SignatureVerifier:
    """HMAC signature verifier for webhook requests."""

    def __init__(self, secret: Optional[str] = None):
        self.secret = secret or get_webhook_secret()
        self.logger = get_logger()
        self.enabled = bool(self.secret)

    def verify_request(self, payload: bytes, signature_header: str) -> bool:
        if not self.enabled:
            return True

        if not signature_header:
            self.logger.warning("Missing signature header")
            return False

        signature = signature_header
        if signature_header.startswith("sha256="):
            signature = signature_header[7:]

        result = verify_signature(payload, signature, self.secret)
        if not result:
            self.logger.warning("Signature verification failed")
        return result
