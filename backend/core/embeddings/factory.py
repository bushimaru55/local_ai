"""
Embedding provider の取得。
EMBEDDING_PROVIDER または DB の LLMProviderSetting（is_default + usage_type embedding/both）に応じて差し替え可能。
"""
from django.conf import settings

from .base import BaseEmbeddingProvider
from .ollama import OllamaEmbeddingProvider
from .openai_provider import OpenAIEmbeddingProvider

_provider_instance: BaseEmbeddingProvider | None = None


def get_embedding_provider_from_setting(provider_setting):
    """
    LLMProviderSetting から Embedding provider を組み立てる。
    usage_type が embedding または both で、embedding 用モデルが使える場合のみ返す。
    それ以外は None（呼び出し側でフォールバック）。
    """
    if not provider_setting or not getattr(provider_setting, "usage_type", None):
        return None
    usage = (provider_setting.usage_type or "").lower()
    if usage not in ("embedding", "both"):
        return None

    provider_type = (provider_setting.provider_type or "").lower()
    base_url = (provider_setting.base_url or "").strip()
    timeout = provider_setting.timeout_seconds or 120
    embed_model = (provider_setting.embedding_model or "").strip()

    if provider_type in ("openai", "openai_compatible"):
        dimensions = getattr(settings, "EMBEDDING_DIMENSIONS", 768)
        return OpenAIEmbeddingProvider(
            api_key=provider_setting.api_key or "",
            base_url=base_url or "https://api.openai.com/v1",
            model=embed_model or "text-embedding-3-small",
            timeout=timeout,
            dimensions=dimensions,
        )
    if provider_type == "ollama":
        from django.conf import settings as django_settings
        return OllamaEmbeddingProvider(
            base_url=base_url or getattr(django_settings, "OLLAMA_BASE_URL", "http://localhost:11434"),
            model=embed_model or getattr(django_settings, "OLLAMA_EMBED_MODEL", "nomic-embed-text"),
            timeout=timeout,
        )
    return None


def get_embedding_provider(provider_setting=None) -> BaseEmbeddingProvider:
    """
    設定に応じた Embedding provider を返す。
    1. provider_setting が渡されていればそれで組み立て（embedding/both の場合のみ）
    2. 渡されていなければ DB の is_default=True かつ is_active=True で usage_type が embedding/both のものを使用
    3. なければ EMBEDDING_PROVIDER 環境設定にフォールバック（ollama / openai）
    DB から取得した provider はキャッシュしない（管理画面でデフォルト切替後すぐ反映）。
    """
    global _provider_instance
    if provider_setting is not None:
        prov = get_embedding_provider_from_setting(provider_setting)
        if prov is not None:
            return prov

    try:
        from apps.llm_providers.models import LLMProviderSetting
        default_setting = LLMProviderSetting.objects.filter(
            is_active=True, is_default=True,
        ).first()
        if default_setting:
            prov = get_embedding_provider_from_setting(default_setting)
            if prov is not None:
                return prov  # DB 由来はキャッシュしない
    except Exception:
        pass

    if _provider_instance is not None:
        return _provider_instance

    provider = (getattr(settings, "EMBEDDING_PROVIDER", "ollama") or "ollama").lower()
    if provider == "openai":
        _provider_instance = OpenAIEmbeddingProvider()
    else:
        _provider_instance = OllamaEmbeddingProvider()
    return _provider_instance


def embed_text(text: str) -> list[float] | None:
    """1件のテキストの embedding。失敗時 None。"""
    return get_embedding_provider().embed_text(text)


def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """複数テキストの embedding。失敗時 None。"""
    return get_embedding_provider().embed_texts(texts)
