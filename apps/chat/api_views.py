"""DRF API views for channels, messages, and hardened local file downloads."""
from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.chat.models import Channel, ChatMessage, FileAsset
from apps.chat.serializers import ChannelSerializer, ChatMessageSerializer
from apps.chat.services.messaging import post_chat_message
from apps.chat.services.storage import build_safe_file_response


@method_decorator(csrf_exempt, name="dispatch")
class ChannelListCreateAPIView(APIView):
    def get(self, request):
        channels = Channel.objects.all().order_by("created_at")
        return Response(ChannelSerializer(channels, many=True).data)

    def post(self, request):
        serializer = ChannelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channel = serializer.save()
        return Response(ChannelSerializer(channel).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_exempt, name="dispatch")
class ChannelMessageListCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, slug: str):
        channel = get_object_or_404(Channel, slug=slug)
        try:
            limit = min(max(int(request.GET.get("limit", 50)), 1), 100)
        except ValueError:
            limit = 50

        qs = ChatMessage.objects.filter(channel=channel).select_related("file_asset", "channel")
        before_id = request.GET.get("before")
        if before_id:
            ref = ChatMessage.objects.filter(id=before_id, channel=channel).first()
            if ref:
                qs = qs.filter(created_at__lt=ref.created_at)

        items = list(qs.order_by("-created_at")[: limit + 1])
        has_more = len(items) > limit
        items = items[:limit]
        next_before = str(items[-1].id) if has_more and items else None
        items.reverse()

        return Response(
            {
                "results": ChatMessageSerializer(items, many=True).data,
                "next_before": next_before,
            }
        )

    def post(self, request, slug: str):
        channel = get_object_or_404(Channel, slug=slug)
        sender_name = (request.data.get("sender_name") or "").strip()
        content = (request.data.get("content") or "").strip()
        uploaded_file = request.FILES.get("file")

        if not content and uploaded_file is None:
            return Response(
                {"error": "กรุณาพิมพ์ข้อความหรือแนบไฟล์"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            msg = post_chat_message(
                channel=channel,
                sender_name=sender_name,
                content=content,
                uploaded_file=uploaded_file,
            )
        except ValidationError as exc:
            return Response({"error": str(exc.message)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ChatMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class FileAssetDownloadView(View):
    """Stream or download a local FileAsset with Path Traversal & Stored XSS guards."""

    def get(self, request, file_id):
        asset = get_object_or_404(FileAsset, id=file_id)
        force_download = request.GET.get("download") in {"1", "true", "yes"}
        try:
            return build_safe_file_response(asset, force_download=force_download)
        except PermissionDenied:
            return JsonResponse({"error": "Forbidden"}, status=403)
