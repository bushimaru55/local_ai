# ナレッジ Chunk 設計（フェーズ6）

KnowledgeSource 全文注入から、KnowledgeChunk 単位注入へ移行した構成。  
既存の PromptProfile / KnowledgeSource / AppDefinition / chat 実行フローは変更せず拡張のみ。

---

## 責務分離（壊さない）

| レイヤ | 役割 |
|--------|------|
| PromptProfile | 人格・方針・制約（構造化 system prompt） |
| KnowledgeSource | 事実データの「ソース」単位（CRUD・AppDefinition M2M） |
| KnowledgeChunk | ソースを分割した「チャンク」単位（検索・注入の対象） |
| ProviderSetting | LLM 接続設定 |
| chat/services | 実行時組み立て（query 抽出 → 検索 → context 注入） |

---

## モデル

- **KnowledgeSource**: 既存のまま（title, slug, description, content, is_active）
- **KnowledgeChunk**: knowledge_source (FK CASCADE), chunk_index, content, char_count, is_active。  
  UniqueConstraint(knowledge_source, chunk_index)。将来 embedding / token_count 追加を想定。

---

## chunk 生成

- **split_text_into_chunks(text, max_chars, overlap_chars)**: 段落（\n\n）優先で分割、長段落は文字数分割＋overlap（apps.knowledge.services）
- **rebuild_chunks_for_knowledge_source(source)**: 既存 chunk 削除 → content を分割 → KnowledgeChunk 作成
- **保存時**: post_save で KnowledgeSource 保存のたびに chunk 再構築（apps.knowledge.signals）

定数: CHUNK_MAX_CHARS=1000, CHUNK_OVERLAP_CHARS=150（services に集約）

---

## 検索・注入フロー（chat 実行時）

1. **候補取得**: Room.ai_app に紐づく is_active な KnowledgeSource（content 非空）を最大 MAX_KNOWLEDGE_SOURCES_CANDIDATES 件
2. **chunk 取得**: その source に属する is_active な KnowledgeChunk を get_active_chunks_for_sources で取得（最大 MAX_KNOWLEDGE_CHUNKS_CANDIDATES）
3. **chunk あり**: query_terms = extract_query_terms_from_room(room) → select_relevant_knowledge_chunks → render_knowledge_context_from_chunks（上位 MAX_KNOWLEDGE_CHUNKS_FOR_CONTEXT、MAX_KNOWLEDGE_CONTEXT_CHARS まで）
4. **chunk なし（未生成）**: 従来どおり select_relevant_knowledge_sources → render_knowledge_context_from_sources（フォールバック）
5. スコアで 1 件も選ばれない場合は knowledge context は付けない（ノイズなし）

---

## API

- **KnowledgeSource 詳細**: chunk_count, chunks（簡易一覧 id/chunk_index/char_count/is_active）
- **GET /api/ai-apps/<slug>/knowledge-context-preview/?query=...**: chunk あり時は selected_chunks（id, knowledge_source_id, knowledge_source_title, chunk_index, score）と rendered_context。chunk なし時は selected_knowledge_sources と rendered_context

---

## フェーズ7 最小RAG（意味検索）

- **pgvector**: KnowledgeChunk.embedding (VectorField 768次元, null=True)。embedding_model, embedding_updated_at でメタ記録。未設定時はキーワード検索にフォールバック
- **embedding 抽象層**: core/embeddings（BaseEmbeddingProvider, get_embedding_provider, OllamaEmbeddingProvider）。core/embedding は委譲で互換
- **chunk 作成時**: rebuild_chunks_for_knowledge_source 内で provider.embed_text して _save_chunk_embedding（モデル名・更新日時も保存）
- **再生成**: rebuild_embedding_for_chunk(chunk), rebuild_embeddings_for_source(source), rebuild_embeddings_for_all_chunks()。管理コマンド rebuild_knowledge_embeddings（--all / --source_id）。管理画面アクション
- **類似検索**: search_similar_chunks(source_ids, query_embedding), select_relevant_chunks_by_vector(sources, query_text)。失敗時は None でキーワード検索へ
- **chat**: vector を優先し、結果が空 or 取得失敗なら既存の select_relevant_knowledge_chunks を使用
- **preview API**: search_type / search_mode (vector / keyword / source)、selected_chunks に similarity（vector 時）または score（keyword 時）
- **Fallback 方針**: vector 実行 → ヒットありなら採用 → 失敗/未整備なら keyword → keyword ヒットありなら採用 → どちらもダメなら context なし。詳細は phase7-rag-implementation.md

---

## 変更履歴

| 日付 | 変更点 |
|------|--------|
| 2025-03-09 | 新規作成（フェーズ6 完了時点の設計を AIdocs に記録） |
| 2025-03-09 | フェーズ7 最小RAG（embedding / pgvector / 類似検索）を追記 |
| 2025-03-09 | フェーズ7 拡張: embedding 抽象層・メタ・再生成・fallback 方針を追記 |
