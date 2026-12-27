"""Django Admin for DailyDigest and KnowledgeChunk."""
from django.contrib import admin

from apps.knowledge.models import DailyDigest, KnowledgeChunk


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
