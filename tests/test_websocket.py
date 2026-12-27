"""Tests for single-use WebSocket tickets and ChatConsumer real-time broadcast."""
from __future__ import annotations

import pytest
from channels.routing import URLRouter
from channels.testing.websocket import WebsocketCommunicator

from apps.chat.routing import websocket_urlpatterns
from apps.core.services.ws_ticket import consume_ws_ticket, issue_ws_ticket


def test_ws_ticket_single_use_and_channel_binding():
    issued = issue_ws_ticket("general", "ต้น")
    token = issued["ticket"]
    assert issued["expires_in"] == 30

    # Wrong channel slug must fail
    assert consume_ws_ticket(token, expected_slug="dev") is None

    # Correct channel succeeds once
    payload = consume_ws_ticket(token, expected_slug="general")
    assert payload is not None
    assert payload["sender"] == "ต้น"

    # Replay must be rejected
    assert consume_ws_ticket(token, expected_slug="general") is None


@pytest.mark.asyncio
async def test_chat_consumer_rejects_invalid_ticket():
    app = URLRouter(websocket_urlpatterns)
    communicator = WebsocketCommunicator(app, "/ws/chat/general/?ticket=bad-ticket")
    connected, close_code = await communicator.connect()
    assert connected is False
    assert close_code == 4401


@pytest.mark.asyncio
async def test_chat_consumer_accepts_valid_ticket_and_pings():
    app = URLRouter(websocket_urlpatterns)
    ticket = issue_ws_ticket("general", "มายด์")["ticket"]
    communicator = WebsocketCommunicator(app, f"/ws/chat/general/?ticket={ticket}")
    connected, _ = await communicator.connect()
    assert connected is True

    await communicator.send_json_to({"type": "ping"})
    reply = await communicator.receive_json_from()
    assert reply == {"type": "pong"}

    await communicator.disconnect()
