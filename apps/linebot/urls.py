from django.urls import path

from apps.linebot import views

urlpatterns = [
    path("webhook/", views.line_webhook_view, name="api_line_webhook"),
]
