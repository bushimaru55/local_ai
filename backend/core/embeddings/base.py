"""
Embedding 取得の抽象基底。
将来 OpenAI / Ollama / 他 provider に拡張しやすい形。
"""
from abc import ABC, abstractmethod


class EmbeddingError(Exception):
    """Embedding 取得失敗の基底例外。"""


class BaseEmbeddingProvider(ABC):
    """Embedding provider の抽象基底。"""

    @abstractmethod
    def embed_text(self, text: str) -> list[float] | None:
        """
        1件のテキストの embedding を返す。
        失敗時は None（呼び出し側で fallback 可能）。
        """
        pass

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]] | None:
        """
        複数テキストの embedding を返す。
        失敗時は None。成功時は len(texts) 長のリスト。
        """
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """使用しているモデル名（記録用）。"""
        pass

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """embedding 次元数。"""
        pass
