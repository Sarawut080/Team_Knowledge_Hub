"""Models for external raw events (Discord/ClickUp/LINE Group) and sync cursors."""
from __future__ import annotations

import uuid

from django.db import models


class ExternalRawEvent(models.Model):
    class Source(models.TextChoices):
        CLICKUP = "clickup", "ClickUp"
        DISCORD = "discord", "Discord"
        LINE_GROUP = "line_group", "LINE Group"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=30, choices=Source.choices)
    external_id = models.CharField(max_length=255)
    scope_name = models.CharField(max_length=255)
    author_name = models.CharField(max_length=150, default="Unknown")
    content = models.TextField()
    source_url = models.TextField(blank=True, default="")
    event_time = models.DateTimeField()
    is_digested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "external_raw_events"
        ordering = ["-event_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="uniq_ext_event_source_id",
            )
        ]
        indexes = [
            models.Index(
                fields=["is_digested"],
                condition=models.Q(is_digested=False),
                name="idx_ext_events_undigested",
            )
        ]

    def __str__(self) -> str:
        return f"[{self.source}] {self.scope_name}: {self.content[:40]}"


class SyncCursor(models.Model):
    class Connector(models.TextChoices):
        CLICKUP = "clickup", "ClickUp"
        GDRIVE = "gdrive", "Google Drive"
        DISCORD = "discord", "Discord"

    class Status(models.TextChoices):
        IDLE = "idle", "Idle"
        OK = "ok", "OK"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connector = models.CharField(max_length=30, choices=Connector.choices)
    target_id = models.CharField(max_length=255)
    target_name = models.CharField(max_length=255, blank=True, default="")
    last_cursor = models.TextField(blank=True, default="")
    last_status = models.CharField(max_length=20, choices=Status.choices, default=Status.IDLE)
    last_error = models.TextField(blank=True, default="")
    last_run_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "sync_cursors"
        ordering = ["connector", "target_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["connector", "target_id"],
                name="uniq_sync_cursor_target",
            )
        ]

    def __str__(self) -> str:
        return f"{self.connector}:{self.target_name or self.target_id} ({self.last_status})"
