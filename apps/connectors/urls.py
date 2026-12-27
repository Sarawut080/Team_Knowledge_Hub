from django.urls import path

from apps.connectors import views

urlpatterns = [
    path("connections/", views.connections_page, name="connections_page"),
    path("api/connectors/status/", views.connectors_status_api, name="api_connectors_status"),
]
