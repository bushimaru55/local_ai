"""
Embedding 取得の互換レイヤ。core.embeddings に委譲する。
既存の get_embedding / get_embeddings を維持しつつ、実装は core.embeddings に集約。
"""
from core.embeddings import embed_text, embed_texts

get_embedding = embed_text
get_embeddings = embed_texts

__all__ = ["get_embedding", "get_embeddings"]
