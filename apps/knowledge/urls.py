"""URL routes for Knowledge (Ask AI & Daily Digest)."""
from django.urls import path

from apps.knowledge import api_views, views

urlpatterns = [
    path("ask/", views.ask_page, name="ask_page"),
    path("digest/", views.digest_page, name="digest_page"),
    path("api/rag/ask/", api_views.rag_ask_api, name="api_rag_ask"),
    path("api/digests/", api_views.digests_api, name="api_digests"),
]
