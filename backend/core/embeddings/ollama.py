"""
Ollama /api/embed を利用する Embedding provider。
"""
import logging
import requests
from django.conf import settings

from .base import BaseEmbeddingProvider

logger = logging.getLogger(__name__)


class OllamaEmbeddingProvider(BaseEmbeddingProvider):
    """Ollama /api/embed で embedding を取得する。"""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
    ):
        self._base_url = (base_url or getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434") or "").rstrip("/")
        self._model = model or getattr(settings, "OLLAMA_EMBED_MODEL", "nomic-embed-text")
        self._timeout = timeout if timeout is not None else getattr(settings, "OLLAMA_TIMEOUT", 120)
        self._dimensions = getattr(settings, "EMBEDDING_DIMENSIONS", 768)

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed_text(self, text: str) -> list[float] | None:
        if not text or not isinstance(text, str) or not text.strip():
            logger.debug("embed_text skipped: empty or invalid text")
            return None
        url = f"{self._base_url}/api/embed"
        payload = {"model": self._model, "input": text.strip()}
        try:
            r = requests.post(url, json=payload, timeout=self._timeout)
            r.raise_for_status()
            data = r.json()
            emb = data.get("embeddings")
            if emb and isinstance(emb, list) and len(emb) > 0:
                vec = emb[0] if isinstance(emb[0], list) else emb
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
        url = f"{self._base_url}/api/embed"
        payload = {"model": self._model, "input": inputs}
        try:
            r = requests.post(url, json=payload, timeout=self._timeout)
            r.raise_for_status()
            data = r.json()
            emb = data.get("embeddings")
            if not emb or not isinstance(emb, list) or len(emb) != len(inputs):
                return None
            result = []
            for vec in emb:
                if isinstance(vec, list) and all(isinstance(x, (int, float)) for x in vec):
                    result.append([float(x) for x in vec])
                else:
                    return None
            return result
        except Exception as e:
            logger.warning(
                "embed_texts failed: %s (url=%s, model=%s, num_inputs=%s)",
                e, f"{self._base_url}/api/embed", self._model, len(inputs),
                exc_info=True,
            )
            return None
