from django.conf import settings

from .base import BaseLLMClient
from .ollama import OllamaClient
from .openai_client import OpenAIClient


def get_llm_client_from_setting(provider_setting) -> BaseLLMClient:
    """
    LLMProviderSetting インスタンスからクライアントを組み立てる。
    """
    base_url = (provider_setting.base_url or "").strip()
    model = (provider_setting.default_model or "").strip()
    timeout = provider_setting.timeout_seconds or 120

    if provider_setting.provider_type == "ollama":
        return OllamaClient(
            base_url=base_url or getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434"),
            model=model or getattr(settings, "OLLAMA_MODEL", "llama3.2:3b"),
            timeout=timeout,
        )
    if provider_setting.provider_type in ("openai", "openai_compatible"):
        return OpenAIClient(
            api_key=provider_setting.api_key or "",
            base_url=base_url or "https://api.openai.com/v1",
            model=model or "gpt-3.5-turbo",
            timeout=timeout,
        )
    if provider_setting.provider_type == "vllm":
        # vLLM は多くの場合 OpenAI 互換 API を提供
        return OpenAIClient(
            api_key=provider_setting.api_key or "",
            base_url=base_url or "http://localhost:8000/v1",
            model=model or "",
            timeout=timeout,
        )
    raise ValueError(f"Unknown provider_type: {provider_setting.provider_type}")


def get_llm_client(provider_setting=None) -> BaseLLMClient:
    """
    1. provider_setting が渡されていればそれでクライアントを返す
    2. 渡されていなければ DB の is_default=True かつ is_active=True を使用
    3. なければ env 設定にフォールバック
    """
    if provider_setting is not None:
        return get_llm_client_from_setting(provider_setting)

    try:
        from apps.llm_providers.models import LLMProviderSetting
        default_setting = LLMProviderSetting.objects.filter(is_active=True, is_default=True).first()
        if default_setting:
            return get_llm_client_from_setting(default_setting)
    except Exception:
        pass

    # env フォールバック（既存挙動）
    provider = getattr(settings, "LLM_PROVIDER", "ollama").lower()
    if provider == "ollama":
        return OllamaClient(
            base_url=getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434"),
            model=getattr(settings, "OLLAMA_MODEL", "llama3.2:3b"),
            timeout=getattr(settings, "OLLAMA_TIMEOUT", 120),
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
