from django.contrib import admin

from apps.connectors.models import ExternalRawEvent, SyncCursor


@admin.register(ExternalRawEvent)
class ExternalRawEventAdmin(admin.ModelAdmin):
    list_display = ("source", "scope_name", "author_name", "event_time", "is_digested")
    list_filter = ("source", "is_digested")
    search_fields = ("scope_name", "author_name", "content")


@admin.register(SyncCursor)
class SyncCursorAdmin(admin.ModelAdmin):
    list_display = ("connector", "target_name", "last_status", "last_run_at")
    list_filter = ("connector", "last_status")
    search_fields = ("target_name", "target_id")
