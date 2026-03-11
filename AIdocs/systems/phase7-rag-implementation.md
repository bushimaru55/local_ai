# フェーズ7 本格RAG 最小実装

AIdocs の development-phases.md / knowledge-chunk-design.md を前提に、意味検索で chunk を選ぶ最小実装を記録する。

---

## 1. 追加・変更したモデル

- **KnowledgeChunk**
  - 既存: embedding (VectorField 768, null=True), chunk_index, content, char_count, is_active
  - **追加**: embedding_model (CharField, blank=True), embedding_updated_at (DateTimeField, null=True, blank=True)

Migration: 0004_chunk_embedding_meta で上記2フィールドを追加。

---

## 2. migration の有無

- **あり**
  - `apps/knowledge/migrations/0003_pgvector_embedding.py`: VectorExtension() + embedding カラム（既存）
  - `apps/knowledge/migrations/0004_chunk_embedding_meta.py`: embedding_model, embedding_updated_at 追加

---

## 3. pgvector 導入方法

- **方法**: Django migration で `VectorExtension()` を実行（0003）。
- **前提**: PostgreSQL に pgvector 拡張がインストールされていること。
  - Docker の場合: イメージに pgvector を含めるか、init で `CREATE EXTENSION IF NOT EXISTS vector;` を実行する。
  - 手元 PostgreSQL: `CREATE EXTENSION vector;` を DB で実行してから `python manage.py migrate knowledge` を実行。
- **運用**: 新規 DB の場合は 0003 適用前に extension を有効化する必要あり。compose の init SQL に上記 CREATE EXTENSION を追加することを推奨。

---

## 4. embedding provider の構成

- **core/embeddings/**
  - **base.py**: `BaseEmbeddingProvider`（embed_text, embed_texts, model_name, dimensions）、`EmbeddingError`
  - **factory.py**: `get_embedding_provider()`（EMBEDDING_PROVIDER に応じて返す）、`embed_text`, `embed_texts`
  - **ollama.py**: `OllamaEmbeddingProvider`（Ollama /api/embed 利用）
- **core/embedding/**（互換レイヤ）: `get_embedding` / `get_embeddings` は core.embeddings に委譲。
- **設定**: EMBEDDING_PROVIDER（既定 "ollama"）, OLLAMA_EMBED_MODEL, EMBEDDING_DIMENSIONS。将来 OpenAI 等を追加する場合は factory に分岐を追加。

---

## 5. embedding 再生成方法

| 方法 | 説明 |
|------|------|
| **管理コマンド** | `python manage.py rebuild_knowledge_embeddings --all`（全 chunk）、`--source_id=N`（指定 Source 配下のみ） |
| **管理画面** | KnowledgeSource 一覧で複数選択 → アクション「選択したソースの chunk embedding を再生成」。KnowledgeChunk 一覧で複数選択 → 「選択した chunk の embedding を再生成」 |
| **サービス** | `rebuild_embedding_for_chunk(chunk)`、`rebuild_embeddings_for_source(source)`、`rebuild_embeddings_for_all_chunks()`（戻り値は件数または {"updated","failed"}） |
| **自動** | KnowledgeSource 保存時の signal で `rebuild_chunks_for_knowledge_source` が呼ばれ、新規 chunk 作成時に embedding を生成して保存。 |

---

## 6. 類似検索の実行例

- `search_similar_chunks(source_ids, query_embedding, top_n)`  
  - 対象: 指定 source に属する is_active かつ embedding 非 null の chunk。  
  - pgvector の CosineDistance で order_by("distance","id")、上位 top_n 件。  
  - 戻り値: [(chunk, similarity), ...]。similarity = 1 - distance。
- `select_relevant_chunks_by_vector(sources, query_text, top_n)`  
  - query_text を embed_text でベクトル化し、上記 search_similar_chunks を呼ぶ。  
  - 失敗時は None（呼び出し側で keyword fallback）。

---

## 7. preview API のレスポンス例

- **vector でヒットした場合**
```json
{
  "query": "料金プランを教えて",
  "search_type": "vector",
  "search_mode": "vector",
  "selected_chunks": [
    {
      "id": 10,
      "knowledge_source_id": 1,
      "knowledge_source_title": "料金プラン",
      "chunk_index": 0,
      "similarity": 0.8234
    }
  ],
  "rendered_context": "[KNOWLEDGE]\n- ソース: 料金プラン\n  チャンク: 0\n  内容:\n..."
}
```
- **keyword fallback 時**: search_type / search_mode が "keyword"。selected_chunks に "score" を返す。
- **chunk 未生成で source 単位の時**: search_type / search_mode が "source"。selected_knowledge_sources を返す。

---

## 8. chat 実行時の messages 構成例

- 従来どおり: 1) PromptProfile の system、2) knowledge context（[KNOWLEDGE]）、3) user/assistant 履歴。
- knowledge 取得の優先順:
  1. **vector search** で関連 chunk を取得 → ヒットすればそれを [KNOWLEDGE] に使用。
  2. 失敗・未整備・0件 → **keyword search**（既存の select_relevant_knowledge_chunks）で chunk を取得。
  3. それもヒットなし → knowledge context なし。

---

## 9. Execution への search_mode 記録

- チャット送信で LLM 成功時、`build_llm_messages` が返す `knowledge_search_mode` を Execution の `result` に含めて保存している。
- `result.knowledge_search_mode`: `"vector"` | `"keyword"` | `"source"` | `"none"`。API で Execution 詳細を取得すれば確認可能。

---

## 10. vector ヒットあり / vector 失敗 / keyword fallback / no context の違い

| 状況 | 動作 |
|------|------|
| **vector 成功・ヒットあり** | select_relevant_chunks_by_vector が 1 件以上返す → その chunk で render_knowledge_context_from_chunks。search_mode は "vector"。 |
| **vector 失敗** | get_embedding が None または search_similar_chunks が例外 → select_relevant_chunks_by_vector が None。keyword fallback。 |
| **vector 0件** | search_similar_chunks が空 → None 扱いで keyword fallback。 |
| **keyword fallback・ヒットあり** | select_relevant_knowledge_chunks でスコア付き chunk を取得 → render_knowledge_context_from_chunks。search_mode は "keyword"。 |
| **keyword もヒットなし** | knowledge context は空文字（注入しない）。 |
| **chunk 未生成** | get_active_chunks_for_sources が空 → source 単位の select_relevant_knowledge_sources + render_knowledge_context_from_sources。 |

---

## 11. 設定値

| 設定 | 既定 | 説明 |
|------|------|------|
| EMBEDDING_PROVIDER | "ollama" | 使用する embedding provider |
| OLLAMA_EMBED_MODEL | "nomic-embed-text" | Ollama の embedding モデル |
| EMBEDDING_DIMENSIONS | 768 | embedding 次元数（モデルと一致させる） |
| RAG_VECTOR_TOP_K | 10 | 類似検索で返す最大 chunk 数 |
| RAG_MAX_CONTEXT_CHARS | 12000 | knowledge context の最大文字数 |
| RAG_KEYWORD_FALLBACK_ENABLED | True | keyword fallback を有効にするか（将来用） |

---

## 12. 変更ファイル一覧

| ファイル | 変更内容 |
|----------|----------|
| apps/knowledge/models.py | embedding_model, embedding_updated_at 追加 |
| apps/knowledge/migrations/0004_chunk_embedding_meta.py | 新規 |
| core/embeddings/base.py | 新規（抽象基底・例外） |
| core/embeddings/factory.py | 新規（get_embedding_provider, embed_text, embed_texts） |
| core/embeddings/ollama.py | 新規（OllamaEmbeddingProvider） |
| core/embeddings/__init__.py | 新規 |
| core/embedding/__init__.py | core.embeddings に委譲 |
| core/embedding/ollama.py | core.embeddings に委譲 |
| apps/knowledge/services.py | _save_chunk_embedding, rebuild_embedding_for_chunk, rebuild_embeddings_for_source, rebuild_embeddings_for_all_chunks 追加。rebuild_chunks で provider とメタ保存。search_similar_chunks で RAG_VECTOR_TOP_K 参照 |
| apps/knowledge/management/commands/rebuild_knowledge_embeddings.py | 新規（--all, --source_id） |
| apps/knowledge/admin.py | embedding 再生成アクション、inline に embedding_model/embedding_updated_at、Chunk に has_embedding 表示 |
| config/settings/base.py | EMBEDDING_PROVIDER, RAG_VECTOR_TOP_K, RAG_MAX_CONTEXT_CHARS, RAG_KEYWORD_FALLBACK_ENABLED 追加 |
| apps/ai_apps/api_views.py | preview レスポンスに search_mode 追加 |
| apps/chat/services.py | render_knowledge_context → (str, str)、build_llm_messages → (messages, meta)、Execution.result に knowledge_search_mode を保存 |
| docker-compose.yml | db を pgvector/pgvector:pg16 に変更、init ボリューム追加 |
| docker/postgres/init/01-pgvector.sql | 新規（CREATE EXTENSION vector） |
| apps/knowledge/management/commands/check_pgvector.py | 新規（pgvector 有効確認） |
| AIdocs/runbooks/phase7-verification.md | 新規（動作確認・安定化手順とケース別挙動） |

---

## 13. 次にやるべき作業（3〜5個）

1. **Docker/Compose**: 済。pgvector/pgvector:pg16 と docker/postgres/init/01-pgvector.sql で拡張を有効化。`python manage.py check_pgvector` で確認可能。
2. **既存 chunk の一括 embedding**: `python manage.py rebuild_knowledge_embeddings --all`。手順は runbooks/phase7-verification.md。
3. **OpenAI embedding の追加**: core/embeddings に OpenAIEmbeddingProvider を追加し、EMBEDDING_PROVIDER=openai で切替可能にする（キーは env 参照）。
4. **Execution への search_mode 記録**: 済。result.knowledge_search_mode に "vector"|"keyword"|"source"|"none" を保存。
5. **評価・観測**: 意味検索の品質確認や、RAG_VECTOR_TOP_K / RAG_MAX_CONTEXT_CHARS のチューニング。runbook に初期チューニングの目安を記載。

---

## Fallback 方針（コード・説明で明示）

1. **vector search を実行**
2. **vector 成功かつヒットあり** → 採用
3. **vector 失敗 or embedding 未整備** → **keyword search fallback**
4. **keyword ヒットあり** → 採用
5. **どちらもダメ** → **context なし**

この順序は `apps/chat/services.py` の `render_knowledge_context` および `apps/ai_apps/api_views.py` の `knowledge_context_preview` に実装済み。

**フェーズ7.6 以降**: chunk あり時は **hybrid search**（vector + keyword 統合）を最優先で使用。しきい値（RAG_VECTOR_MIN_SIMILARITY）未満の vector 候補は除外。詳細は **systems/phase7.6-hybrid-search.md** を参照。

---

## 変更履歴

| 日付 | 変更点 |
|------|--------|
| 2025-03-09 | 新規作成。フェーズ7 最小実装の仕様・構成・手順を AIdocs に記録 |
| 2026-03-10 | フェーズ7.6 拡張（hybrid search 最優先・fallback 記載更新）を追記 |
