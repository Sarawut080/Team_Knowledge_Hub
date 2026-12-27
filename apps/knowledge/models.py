"""Models for Daily Digests and RAG Knowledge Chunks."""
from __future__ import annotations

import uuid

from django.db import models


class DailyDigest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    digest_date = models.DateField(db_index=True)
    source = models.CharField(max_length=30)  # web_chat, discord, clickup, gdrive, line_group
    scope_name = models.CharField(max_length=255)
    summary_markdown = models.TextField()
    action_items = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "daily_digests"
        ordering = ["-digest_date", "source", "scope_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["digest_date", "source", "scope_name"],
                name="uniq_daily_digest_scope",
            )
        ]

    def __str__(self) -> str:
        return f"{self.digest_date} [{self.source}] {self.scope_name}"


class KnowledgeChunk(models.Model):
    class SourceType(models.TextChoices):
        FILE = "file", "File"
        CLICKUP = "clickup", "ClickUp"
        DIGEST = "digest", "Daily Digest"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_type = models.CharField(max_length=20, choices=SourceType.choices)
    ref_id = models.UUIDField(db_index=True)
    title = models.CharField(max_length=500)
    content = models.TextField()
    source_url = models.TextField(blank=True, default="")
    embedding_model = models.CharField(max_length=120, db_index=True)
    embedding_json = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "knowledge_chunks"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["source_type", "ref_id"], name="idx_chunks_ref"),
            models.Index(fields=["embedding_model", "source_type"], name="idx_chunks_model_src"),
        ]

    def __str__(self) -> str:
        return f"[{self.source_type}] {self.title[:60]}"


class AskThread(models.Model):
    """Persistent multi-turn Ask AI conversation thread."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    owner_name = models.CharField(max_length=120, default="สมาชิกทีม")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "ask_threads"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title[:60]


class AskTurn(models.Model):
    """Single user or assistant turn inside an AskThread."""

    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    thread = models.ForeignKey(AskThread, on_delete=models.CASCADE, related_name="turns")
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    provider_used = models.CharField(max_length=40, blank=True, default="")
    model_name = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ask_turns"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"[{self.role}] {self.content[:50]}"
