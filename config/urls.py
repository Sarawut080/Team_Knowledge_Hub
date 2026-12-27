"""Root URL configuration for Team Knowledge Hub."""
from django.contrib import admin
from django.urls import include, path

from apps.chat.api_views import FileAssetDownloadView
from apps.core import views as core_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", core_views.home_redirect, name="home"),
    path("passcode/", core_views.passcode_page, name="passcode_page"),
    # Core APIs
    path("api/health/", core_views.health_api, name="api_health"),
    path("api/ws-ticket/", core_views.ws_ticket_api, name="api_ws_ticket"),
    path("api/passcode/", core_views.passcode_api, name="api_passcode"),
    # Protected Local File Stream / Download
    path("api/files/<uuid:file_id>/", FileAssetDownloadView.as_view(), name="api_file_download"),
    # Feature Apps
    path("", include("apps.chat.urls")),
    path("", include("apps.knowledge.urls")),
    path("", include("apps.connectors.urls")),
    path("api/line/", include("apps.linebot.urls")),
]
