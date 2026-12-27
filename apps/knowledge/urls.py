"""URL routes for Knowledge (Ask AI, Threads & Daily Digest)."""
from django.urls import path

from apps.knowledge import api_views, views

urlpatterns = [
    path("ask/", views.ask_page, name="ask_page"),
    path("digest/", views.digest_page, name="digest_page"),
    path("api/rag/ask/", api_views.rag_ask_api, name="api_rag_ask"),
    path("api/rag/threads/", api_views.ask_threads_api, name="api_ask_threads"),
    path(
        "api/rag/threads/<uuid:thread_id>/",
        api_views.ask_thread_detail_api,
        name="api_ask_thread_detail",
    ),
    path("api/digests/", api_views.digests_api, name="api_digests"),
]
