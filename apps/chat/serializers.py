"""DRF Serializers for Team Chat & File Assets."""
from rest_framework import serializers

from apps.chat.models import Channel, ChatMessage, FileAsset


class ChannelSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = Channel
        fields = ["id", "name", "slug", "description", "created_at"]
        read_only_fields = ["id", "created_at"]


class FileAssetSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = [
            "id",
            "source",
            "original_name",
            "mime_type",
            "size_bytes",
            "uploaded_by_name",
            "extracted_status",
            "url",
            "download_url",
            "created_at",
        ]

    def get_url(self, obj: FileAsset) -> str:
        return obj.download_url

    def get_download_url(self, obj: FileAsset) -> str:
        return f"{obj.download_url}?download=1"


class ChatMessageSerializer(serializers.ModelSerializer):
    file = FileAssetSerializer(source="file_asset", read_only=True)
    channel_slug = serializers.CharField(source="channel.slug", read_only=True)

    class Meta:
        model = ChatMessage
        fields = [
            "id",
            "channel_slug",
            "sender_name",
            "content",
            "file",
            "created_at",
        ]
