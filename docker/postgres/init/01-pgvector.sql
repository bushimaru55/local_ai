-- pgvector 拡張を有効化（フェーズ7 RAG）
-- Django migration 0003 の VectorExtension() も同様の処理を行うが、
-- コンテナ初回起動時に拡張が利用可能であることを保証する。
CREATE EXTENSION IF NOT EXISTS vector;
