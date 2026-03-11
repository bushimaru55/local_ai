"""
外部チャネル連携用 API。
Webhook 受信 endpoint を提供。認証は webhook 署名検証（将来）で行い、今回はトークン不要。
"""
import logging
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Integration
from .services.dispatcher import process_incoming_event

logger = logging.getLogger(__name__)


class IntegrationEventsView(APIView):
    """
    POST /api/integrations/<slug>/events/
    汎用 webhook 受信。body は JSON。正規化 → allowlist → routing → bridge の順で処理する。
    """
    authentication_classes = []
    permission_classes = []

    def post(self, request, slug=None):
        if not slug:
            return Response(
                {"received": False, "reason": "slug_required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            integration = Integration.objects.get(slug=slug, is_active=True)
        except Integration.DoesNotExist:
            return Response(
                {"received": False, "reason": "integration_not_found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            payload = request.data if request.data else {}
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}
        result = process_incoming_event(integration, payload)
        if result.get("ignored") and not result.get("processed"):
            return Response(result, status=status.HTTP_200_OK)
        return Response(result, status=status.HTTP_200_OK)
