"""Django Admin for DailyDigest, KnowledgeChunk, AskThread, and AskTurn."""
from django.contrib import admin

from apps.knowledge.models import AskThread, AskTurn, DailyDigest, KnowledgeChunk


@admin.register(DailyDigest)
class DailyDigestAdmin(admin.ModelAdmin):
    list_display = ("digest_date", "source", "scope_name", "created_at")
    list_filter = ("source", "digest_date")
    search_fields = ("scope_name", "summary_markdown")


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    list_display = ("source_type", "title", "embedding_model", "updated_at")
    list_filter = ("source_type", "embedding_model")
    search_fields = ("title", "content")
    readonly_fields = ("id", "updated_at")


@admin.register(AskThread)
class AskThreadAdmin(admin.ModelAdmin):
    list_display = ("title", "owner_name", "updated_at")
    search_fields = ("title", "owner_name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(AskTurn)
class AskTurnAdmin(admin.ModelAdmin):
    list_display = ("thread", "role", "provider_used", "model_name", "created_at")
    list_filter = ("role", "provider_used")
    readonly_fields = ("id", "created_at")
