from typing import Any

import requests
from django.conf import settings

from .base import BaseLLMClient
from .exceptions import LLMError, LLMTimeoutError


class OllamaClient(BaseLLMClient):
    """Ollama API を利用する LLM クライアント。"""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
    ):
        self.base_url = (base_url or getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/")
        self.default_model = model or getattr(settings, "OLLAMA_MODEL", "llama3.2:3b")
        self.timeout = timeout if timeout is not None else getattr(settings, "OLLAMA_TIMEOUT", 120)

    def generate_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": False,
        }
        if temperature is not None:
            payload["options"] = {"temperature": temperature}
        payload.update(kwargs)

        try:
            r = requests.post(url, json=payload, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
            # Ollama: {"message": {"role":"assistant","content":"..."}, "done": true}
            return {
                "content": data.get("message", {}).get("content", ""),
                "raw": data,
            }
        except requests.exceptions.Timeout as e:
            raise LLMTimeoutError(f"Ollama request timed out: {e}", cause=e)
        except requests.exceptions.RequestException as e:
            status_code = getattr(e.response, "status_code", None) if hasattr(e, "response") else None
            raise LLMError(
                f"Ollama request failed: {e}",
                status_code=status_code,
                cause=e,
            )
