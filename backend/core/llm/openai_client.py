"""
OpenAI および OpenAI 互換 API 用クライアント。
base_url を任意に指定できるため、公式以外の互換サーバーにも対応。
"""
from typing import Any

import requests
from .base import BaseLLMClient
from .exceptions import LLMError, LLMTimeoutError


class OpenAIClient(BaseLLMClient):
    """OpenAI / OpenAI 互換 API 用。Chat Completions を利用。"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-3.5-turbo",
        timeout: int = 120,
    ):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.default_model = (model or "gpt-3.5-turbo").strip()
        self.timeout = timeout

    def generate_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": False,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        payload.update(kwargs)

        try:
            r = requests.post(url, json=payload, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
        except requests.exceptions.Timeout as e:
            raise LLMTimeoutError(f"OpenAI request timed out: {e}", cause=e)
        except requests.exceptions.RequestException as e:
            status_code = getattr(e.response, "status_code", None) if hasattr(e, "response") else None
            raise LLMError(f"OpenAI request failed: {e}", status_code=status_code, cause=e)

        # OpenAI 形式: choices[0].message.content
        choices = data.get("choices") or []
        content = ""
        if choices:
            msg = choices[0].get("message") if isinstance(choices[0], dict) else None
            if isinstance(msg, dict):
                content = (msg.get("content") or "").strip()
        return {"content": content, "raw": data}
