"""
OpenAI /embeddings API を利用する Embedding provider。
API Key と base_url は LLMProviderSetting または settings から取得。
"""
import logging
import requests
from django.conf import settings

from .base import BaseEmbeddingProvider

logger = logging.getLogger(__name__)

# text-embedding-3-small の既定次元
DEFAULT_OPENAI_EMBED_DIMENSIONS = 1536


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    """OpenAI /v1/embeddings で embedding を取得する。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
        dimensions: int | None = None,
    ):
        self._api_key = (api_key or getattr(settings, "OPENAI_API_KEY", "") or "").strip()
        base = (base_url or getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1") or "").rstrip("/")
        self._base_url = base
        self._model = (model or getattr(settings, "OPENAI_EMBED_MODEL", "text-embedding-3-small") or "text-embedding-3-small").strip()
        self._timeout = timeout if timeout is not None else getattr(settings, "OLLAMA_TIMEOUT", 120)
        self._dimensions = dimensions if dimensions is not None else getattr(settings, "EMBEDDING_DIMENSIONS", DEFAULT_OPENAI_EMBED_DIMENSIONS)

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def _headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }

    def embed_text(self, text: str) -> list[float] | None:
        if not text or not isinstance(text, str) or not text.strip():
            logger.debug("embed_text skipped: empty or invalid text")
            return None
        if not self._api_key:
            logger.warning("embed_text failed: OpenAI API key not set")
            return None
        url = f"{self._base_url}/embeddings"
        payload = {"model": self._model, "input": text.strip()}
        if "text-embedding-3" in self._model and self._dimensions != DEFAULT_OPENAI_EMBED_DIMENSIONS:
            payload["dimensions"] = self._dimensions
        try:
            r = requests.post(url, json=payload, headers=self._headers(), timeout=self._timeout)
            r.raise_for_status()
            data = r.json()
            emb_list = data.get("data") if isinstance(data, dict) else None
            if emb_list and isinstance(emb_list, list) and len(emb_list) > 0:
                emb = emb_list[0]
                vec = emb.get("embedding") if isinstance(emb, dict) else None
                if isinstance(vec, list) and all(isinstance(x, (int, float)) for x in vec):
                    return [float(x) for x in vec]
            logger.warning(
                "embed_text failed: invalid embeddings response from %s (model=%s)",
                url, self._model,
            )
            return None
        except Exception as e:
            logger.warning(
                "embed_text failed: %s (url=%s, model=%s)",
                e, url, self._model,
                exc_info=True,
            )
            return None

    def embed_texts(self, texts: list[str]) -> list[list[float]] | None:
        if not texts:
            return []
        inputs = [t.strip() for t in texts if isinstance(t, str) and t.strip()]
        if not inputs:
            return None
        if not self._api_key:
            logger.warning("embed_texts failed: OpenAI API key not set")
            return None
        url = f"{self._base_url}/embeddings"
        payload = {"model": self._model, "input": inputs}
        if "text-embedding-3" in self._model and self._dimensions != DEFAULT_OPENAI_EMBED_DIMENSIONS:
            payload["dimensions"] = self._dimensions
        try:
            r = requests.post(url, json=payload, headers=self._headers(), timeout=self._timeout)
            r.raise_for_status()
            data = r.json()
            emb_list = data.get("data") if isinstance(data, dict) else None
            if not emb_list or not isinstance(emb_list, list) or len(emb_list) != len(inputs):
                return None
            result = []
            for emb in emb_list:
                vec = emb.get("embedding") if isinstance(emb, dict) else None
                if isinstance(vec, list) and all(isinstance(x, (int, float)) for x in vec):
                    result.append([float(x) for x in vec])
                else:
                    return None
            return result
        except Exception as e:
            logger.warning(
                "embed_texts failed: %s (url=%s, model=%s, num_inputs=%s)",
                e, url, self._model, len(inputs),
                exc_info=True,
            )
            return None
