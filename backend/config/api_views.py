"""
API: ヘルスチェック・LLM疎通テスト
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.llm import LLMError, LLMTimeoutError, get_llm_client


@api_view(["GET"])
@permission_classes([AllowAny])
def api_health(request):
    """GET /api/health/ - 認証不要。status と各サービスの簡易状態を返す。"""
    data = {"status": "ok"}
    try:
        from django.db import connection
        connection.ensure_connection()
        data["database"] = "ok"
    except Exception as e:
        data["database"] = str(e)
    try:
        from django.core.cache import cache
        cache.get("health_ping")
        data["cache"] = "ok"
    except Exception as e:
        data["cache"] = str(e)
    return Response(data, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_chat_test(request):
    """
    POST /api/chat/test/ - LLM抽象層の疎通確認。
    Body: { "messages": [{"role":"user","content":"..."}], "model": null, "temperature": null }
    """
    messages = request.data.get("messages") or [{"role": "user", "content": "Hello"}]
    model = request.data.get("model")
    temperature = request.data.get("temperature")
    if not isinstance(messages, list):
        return Response(
            {"error": "messages must be a list of {role, content}"},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        client = get_llm_client()
        result = client.generate_chat(
            messages=messages,
            model=model,
            temperature=temperature,
        )
        return Response(result, status=status.HTTP_200_OK)
    except LLMTimeoutError as e:
        return Response({"error": "timeout", "detail": str(e)}, status=status.HTTP_504_GATEWAY_TIMEOUT)
    except LLMError as e:
        return Response(
            {"error": "llm_error", "detail": str(e), "status_code": getattr(e, "status_code", None)},
            status=status.HTTP_502_BAD_GATEWAY,
        )
