from abc import ABC, abstractmethod
from typing import Any  # noqa: F401 - re-export for subclasses


class BaseLLMClient(ABC):
    """LLM 呼び出しの抽象基底。provider 差し替え時に実装する。"""

    @abstractmethod
    def generate_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Chat completion を実行し、レスポンス辞書を返す。
        messages: [{"role": "user"|"system"|"assistant", "content": "..."}]
        戻り値は provider により異なるが、少なくとも "content" または "choices" を含む想定。
        """
        pass
