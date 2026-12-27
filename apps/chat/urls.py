"""URL routes for Team Chat (MVT + REST API)."""
from django.urls import path

from apps.chat import api_views, views

urlpatterns = [
    # MVT Web UI
    path("chat/", views.chat_index, name="chat_index"),
    path("chat/new/", views.create_channel_view, name="chat_create_channel"),
    path("chat/<slug:slug>/", views.chat_room, name="chat_room"),
    # REST API
    path("api/chat/channels/", api_views.ChannelListCreateAPIView.as_view(), name="api_channels"),
    path(
        "api/chat/channels/<slug:slug>/messages/",
        api_views.ChannelMessageListCreateAPIView.as_view(),
        name="api_channel_messages",
    ),
]
