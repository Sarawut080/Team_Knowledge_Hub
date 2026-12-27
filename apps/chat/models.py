"""Models for Team Chat channels, messages, and local file assets."""
from __future__ import annotations

import uuid

from django.db import models
from django.utils.text import slugify


class Channel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "channels"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"#{self.slug}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=False) or f"room-{str(self.id)[:8]}"
            self.slug = base[:120]
        super().save(*args, **kwargs)


class FileAsset(models.Model):
    class Source(models.TextChoices):
        CHAT = "chat", "Web Chat"
        LINE = "line", "LINE OA"
        GDRIVE = "gdrive", "Google Drive"

    class ExtractedStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        INDEXED = "indexed", "Indexed"
        SKIPPED = "skipped", "Skipped"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.CHAT)
    external_id = models.CharField(max_length=255, blank=True, default="")
    channel = models.ForeignKey(
        Channel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="files",
    )
    original_name = models.CharField(max_length=500)
    stored_path = models.CharField(max_length=1000)
    mime_type = models.CharField(max_length=150, default="application/octet-stream")
    size_bytes = models.BigIntegerField(default=0)
    uploaded_by_name = models.CharField(max_length=120, default="Unknown")
    sha256_hash = models.CharField(max_length=64, db_index=True)
    extracted_status = models.CharField(
        max_length=20,
        choices=ExtractedStatus.choices,
        default=ExtractedStatus.PENDING,
    )
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "file_assets"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["sha256_hash"], name="idx_file_assets_sha256"),
            models.Index(fields=["source", "external_id"], name="idx_file_assets_source_ext"),
            models.Index(fields=["extracted_status"], name="idx_file_assets_status"),
        ]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.extracted_status})"

    @property
    def download_url(self) -> str:
        return f"/api/files/{self.id}/"


class ChatMessage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    channel = models.ForeignKey(
        Channel,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender_name = models.CharField(max_length=120)
    content = models.TextField(blank=True, default="")
    file_asset = models.ForeignKey(
        FileAsset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chat_messages",
    )
    is_digested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["channel", "-created_at"], name="idx_chat_msg_channel_time"),
            models.Index(
                fields=["is_digested"],
                condition=models.Q(is_digested=False),
                name="idx_chat_msg_undigested",
            ),
        ]

    def __str__(self) -> str:
        return f"[{self.channel.slug}] {self.sender_name}: {self.content[:40]}"
