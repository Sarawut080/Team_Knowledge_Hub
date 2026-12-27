"""Django Channels AsyncWebsocketConsumer for real-time team chat."""
from __future__ import annotations

import json
from urllib.parse import parse_qs

from channels.generic.websocket import AsyncWebsocketConsumer

from apps.core.services.ws_ticket import consume_ws_ticket


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.slug = self.scope["url_route"]["kwargs"]["slug"]
        self.room_group_name = f"chat_{self.slug}"

        ticket = self._extract_ticket()
        payload = consume_ws_ticket(ticket, expected_slug=self.slug)
        if not payload:
            await self.close(code=4401)
            return

        self.sender_name = payload.get("sender", "")
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return

        if payload.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    async def chat_message(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "message",
                    "data": event["data"],
                },
                ensure_ascii=False,
            )
        )

    def _extract_ticket(self) -> str:
        # 1. Prefer Sec-WebSocket-Protocol subprotocol ('ticket.<value>') to keep logs clean
        for proto in self.scope.get("subprotocols", []):
            if proto.startswith("ticket."):
                return proto[len("ticket.") :]
        # 2. Fallback to query string ?ticket=...
        raw_qs = self.scope.get("query_string", b"").decode("utf-8", errors="ignore")
        params = parse_qs(raw_qs)
        tickets = params.get("ticket", [])
        return tickets[0] if tickets else ""
