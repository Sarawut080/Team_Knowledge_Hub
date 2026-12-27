"""Django Admin for Channels, Messages, and FileAssets (with Retry Extract action)."""
from django.contrib import admin

from apps.chat.models import Channel, ChatMessage, FileAsset


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "description", "created_at")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("channel", "sender_name", "short_content", "file_asset", "is_digested", "created_at")
    list_filter = ("channel", "is_digested", "created_at")
    search_fields = ("sender_name", "content")
    readonly_fields = ("id", "created_at")

    @admin.display(description="Content")
    def short_content(self, obj: ChatMessage) -> str:
        return (obj.content or "")[:80]


@admin.register(FileAsset)
class FileAssetAdmin(admin.ModelAdmin):
    list_display = (
        "original_name",
        "source",
        "mime_type",
        "size_bytes",
        "uploaded_by_name",
        "extracted_status",
        "created_at",
    )
    list_filter = ("extracted_status", "source", "created_at")
    search_fields = ("original_name", "uploaded_by_name", "sha256_hash")
    readonly_fields = ("id", "sha256_hash", "stored_path", "created_at")
    actions = ["retry_extract_files"]

    @admin.action(description="Retry Extract & Re-index selected files")
    def retry_extract_files(self, request, queryset):
        from apps.knowledge.services.extractors import index_file_asset

        success = 0
        for asset in queryset:
            asset.extracted_status = FileAsset.ExtractedStatus.PENDING
            asset.error_message = ""
            asset.save(update_fields=["extracted_status", "error_message"])
            index_file_asset(asset)
            if asset.extracted_status in {
                FileAsset.ExtractedStatus.INDEXED,
                FileAsset.ExtractedStatus.SKIPPED,
            }:
                success += 1
        self.message_user(request, f"Processed {queryset.count()} file(s); {success} succeeded.")
