"""Chat messaging service: save, broadcast over Channels, and trigger RAG indexing."""
from __future__ import annotations

import logging
import threading

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import close_old_connections

from apps.chat.models import Channel, ChatMessage, FileAsset
from apps.chat.services.storage import save_uploaded_file

logger = logging.getLogger(__name__)


def serialize_message_payload(msg: ChatMessage) -> dict:
    file_data = None
    if msg.file_asset_id and msg.file_asset:
        fa = msg.file_asset
        file_data = {
            "id": str(fa.id),
            "original_name": fa.original_name,
            "mime_type": fa.mime_type,
            "size_bytes": fa.size_bytes,
            "extracted_status": fa.extracted_status,
            "url": fa.download_url,
            "download_url": f"{fa.download_url}?download=1",
        }
    return {
        "id": str(msg.id),
        "channel_slug": msg.channel.slug,
        "sender_name": msg.sender_name,
        "content": msg.content,
        "file": file_data,
        "created_at": msg.created_at.isoformat(),
    }


def broadcast_message(msg: ChatMessage) -> None:
    """Broadcast a saved message to all WebSocket subscribers of its channel."""
    layer = get_channel_layer()
    if not layer:
        return
    group_name = f"chat_{msg.channel.slug}"
    payload = serialize_message_payload(msg)
    try:
        async_to_sync(layer.group_send)(
            group_name,
            {
                "type": "chat.message",
                "data": payload,
            },
        )
    except Exception as exc:
        logger.warning("WebSocket broadcast skipped for %s: %s", group_name, exc)


def _index_file_in_background(file_asset_id) -> None:
    try:
        close_old_connections()
        from apps.knowledge.services.extractors import index_file_asset

        asset = FileAsset.objects.filter(id=file_asset_id).first()
        if asset:
            index_file_asset(asset)
    except Exception as exc:
        logger.exception("Background indexing failed for %s: %s", file_asset_id, exc)
    finally:
        close_old_connections()


def trigger_file_indexing(file_asset: FileAsset) -> None:
    """Trigger extraction/indexing in background (or sync during tests)."""
    if getattr(settings, "ASYNC_FILE_INDEXING", True):
        thread = threading.Thread(
            target=_index_file_in_background,
            args=(file_asset.id,),
            daemon=True,
        )
        thread.start()
    else:
        from apps.knowledge.services.extractors import index_file_asset

        index_file_asset(file_asset)


def post_chat_message(
    *,
    channel: Channel,
    sender_name: str,
    content: str = "",
    uploaded_file: UploadedFile | None = None,
) -> ChatMessage:
    """Create message (+ optional any-type file), broadcast via WS, and index file."""
    clean_sender = (sender_name or "สมาชิกทีม").strip()[:120] or "สมาชิกทีม"
    clean_content = (content or "").strip()

    file_asset = None
    is_duplicate = False
    if uploaded_file is not None:
        file_asset, is_duplicate = save_uploaded_file(
            uploaded_file,
            source=FileAsset.Source.CHAT,
            uploaded_by_name=clean_sender,
            channel=channel,
        )

    msg = ChatMessage.objects.create(
        channel=channel,
        sender_name=clean_sender,
        content=clean_content,
        file_asset=file_asset,
    )
    broadcast_message(msg)

    if file_asset is not None and not is_duplicate:
        trigger_file_indexing(file_asset)

    return msg
