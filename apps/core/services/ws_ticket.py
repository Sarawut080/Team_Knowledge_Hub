"""Short-lived single-use WebSocket tickets using Django TimestampSigner (no Redis)."""
from __future__ import annotations

import secrets
import threading
import time

from django.core.signing import BadSignature, SignatureExpired, TimestampSigner

TICKET_TTL_SECONDS = 30
_SIGNER_SALT = "team-hub-ws-ticket"
_LOCK = threading.Lock()
_USED_NONCES: dict[str, float] = {}


def _prune_expired(now: float) -> None:
    expired = [nonce for nonce, exp in _USED_NONCES.items() if exp <= now]
    for nonce in expired:
        _USED_NONCES.pop(nonce, None)


def issue_ws_ticket(channel_slug: str, sender_name: str = "") -> dict[str, object]:
    """Issue a signed 30-second single-use WebSocket ticket."""
    signer = TimestampSigner(salt=_SIGNER_SALT)
    payload = {
        "slug": channel_slug,
        "sender": (sender_name or "")[:120],
        "nonce": secrets.token_urlsafe(12),
    }
    token = signer.sign_object(payload)
    return {"ticket": token, "expires_in": TICKET_TTL_SECONDS}


def consume_ws_ticket(
    ticket: str,
    expected_slug: str,
    max_age: int = TICKET_TTL_SECONDS,
) -> dict | None:
    """Validate and consume a WebSocket ticket once. Returns payload or None."""
    if not ticket:
        return None
    signer = TimestampSigner(salt=_SIGNER_SALT)
    try:
        payload = signer.unsign_object(ticket, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None

    if not isinstance(payload, dict) or payload.get("slug") != expected_slug:
        return None

    nonce = payload.get("nonce")
    if not nonce:
        return None

    now = time.monotonic()
    with _LOCK:
        _prune_expired(now)
        if nonce in _USED_NONCES:
            return None
        _USED_NONCES[nonce] = now + max_age + 5

    return payload


def reset_used_nonces() -> None:
    """Helper for isolated unit tests."""
    with _LOCK:
        _USED_NONCES.clear()
