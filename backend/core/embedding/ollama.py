"""
後方互換: 実装は core.embeddings に移行済み。
このモジュールは core.embedding 経由の get_embedding / get_embeddings のみ提供。
"""
from core.embeddings import embed_text, embed_texts

get_embedding = embed_text
get_embeddings = embed_texts
