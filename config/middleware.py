"""Custom security middleware for No-Login Mode + API Key Protection."""
from __future__ import annotations

import hmac
from urllib.parse import urlparse

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect


class TeamPasscodeMiddleware:
    """Optional shared team passcode gate when TEAM_PASSCODE is configured."""

    EXEMPT_PREFIXES = (
        "/api/",
        "/admin/",
        "/static/",
        "/passcode/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        passcode = getattr(settings, "TEAM_PASSCODE", "")
        if not passcode:
            return self.get_response(request)

        if any(request.path.startswith(p) for p in self.EXEMPT_PREFIXES):
            return self.get_response(request)

        if request.session.get("team_passcode_ok") is True:
            return self.get_response(request)

        return redirect(f"/passcode/?next={request.path}")


class ApiKeyOrSessionMiddleware:
    """Protect /api/* with X-API-KEY while allowing same-origin web UI requests.

    Exempt endpoints:
    - /api/health/ (read-only health probe)
    - /api/line/webhook/ (verified via LINE HMAC-SHA256 X-Line-Signature)
    - /api/passcode/ (passcode submission)
    """

    EXEMPT_PATHS = {
        "/api/health/",
        "/api/line/webhook/",
        "/api/passcode/",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if not request.path.startswith("/api/"):
            return self.get_response(request)

        if request.path in self.EXEMPT_PATHS:
            return self.get_response(request)

        expected_key = getattr(settings, "BACKEND_API_KEY", "")
        provided_key = request.headers.get("X-API-KEY", "")
        if expected_key and provided_key and hmac.compare_digest(provided_key, expected_key):
            return self.get_response(request)

        if self._is_same_origin_browser_request(request):
            return self.get_response(request)

        if not expected_key and settings.DEBUG:
            return self.get_response(request)

        return JsonResponse(
            {"error": "Unauthorized", "detail": "Missing or invalid X-API-KEY."},
            status=401,
        )

    @staticmethod
    def _is_same_origin_browser_request(request: HttpRequest) -> bool:
        """Allow requests originating from the Django MVT web UI on the same host."""
        passcode = getattr(settings, "TEAM_PASSCODE", "")
        if passcode and request.session.get("team_passcode_ok") is not True:
            return False

        sec_fetch_site = request.headers.get("Sec-Fetch-Site", "")
        if sec_fetch_site == "same-origin":
            return True

        host = request.get_host()
        for header_name in ("Origin", "Referer"):
            value = request.headers.get(header_name, "")
            if value:
                parsed = urlparse(value)
                if parsed.netloc == host:
                    return True

        return bool(request.user.is_authenticated)
