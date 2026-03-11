"""
Embedding 抽象層。provider 切替しやすく、例外を扱いやすくする。
"""
from .base import BaseEmbeddingProvider, EmbeddingError
from .factory import embed_text, embed_texts, get_embedding_provider, get_embedding_provider_from_setting
from .ollama import OllamaEmbeddingProvider
from .openai_provider import OpenAIEmbeddingProvider

__all__ = [
    "BaseEmbeddingProvider",
    "EmbeddingError",
    "OllamaEmbeddingProvider",
    "OpenAIEmbeddingProvider",
    "embed_text",
    "embed_texts",
    "get_embedding_provider",
    "get_embedding_provider_from_setting",
]
