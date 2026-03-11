# フェーズ7 本格RAG 動作確認結果

実施日: 2025-03-09  
目的: 実装済み RAG 基盤が期待どおり動くかの確認。新機能追加は行わない。

**注意**: 本確認はコード・マイグレーション・設定の検証を中心に行った。`manage.py` 実行は環境要因（Celery 未導入等）で実施できていない項目は「要確認（実行環境で要検証）」とした。実際の DB / API / チャットは実行環境で再確認すること。

---

## 1. DB / pgvector 基盤確認

### 1-1. vector 拡張が有効か

| 項目 | 内容 |
|------|------|
| **実施内容** | migration 0003 の VectorExtension()、check_pgvector コマンドの実装、docker-compose の db イメージと init SQL を確認。 |
| **結果** | **OK**（コード・構成上は問題なし） |
| **補足** | • 0003 で `VectorExtension()` により `CREATE EXTENSION vector` が実行される。• Docker 利用時は `pgvector/pgvector:pg16` と `docker/postgres/init/01-pgvector.sql` で初回起動時に拡張が有効化される。• 手元 PostgreSQL の場合は事前に `CREATE EXTENSION vector;` が必要。• **実行確認**: `python manage.py check_pgvector` で拡張と embedding カラムの存在を確認可能。本環境では manage.py が起動せず未実行。 |
| **実行コマンド例** | `python manage.py migrate knowledge` → 0003, 0004 適用。<br>`python manage.py check_pgvector` → 拡張・カラム確認。<br>DB 直接: `SELECT extname FROM pg_extension WHERE extname = 'vector';` |

### 1-2. embedding 関連カラム確認

| 項目 | 内容 |
|------|------|
| **実施内容** | KnowledgeChunk モデルと migration 0003 / 0004 を確認。 |
| **結果** | **OK** |
| **補足** | • `embedding` (VectorField, dimensions=768, null=True, blank=True) … 0003 で追加。• `embedding_model` (CharField, max_length=128, blank=True) … 0004 で追加。• `embedding_updated_at` (DateTimeField, null=True, blank=True) … 0004 で追加。• `_save_chunk_embedding()` で上記3フィールドを一括保存している。 |

---

## 2. chunk / embedding 生成確認

### 2-1. chunk が存在するか

| 項目 | 内容 |
|------|------|
| **実施内容** | KnowledgeSource 保存時の signal、rebuild_chunks_for_knowledge_source、split_text_into_chunks の流れを確認。 |
| **結果** | **OK**（ロジック上は期待どおり） |
| **補足** | • post_save で `rebuild_chunks_for_knowledge_source` が呼ばれ、content を `split_text_into_chunks` で分割し、chunk_index 連番で KnowledgeChunk を作成。• char_count は `len(t)` で設定。• **実行確認**: 管理画面で KnowledgeSource を保存し、該当 Source の chunk 一覧で件数・chunk_index・char_count を確認すること。 |

### 2-2. embedding 一括再生成

| 項目 | 内容 |
|------|------|
| **実施内容** | `rebuild_knowledge_embeddings` コマンドの実装と `rebuild_embedding_for_chunk` / `rebuild_embeddings_for_source` / `rebuild_embeddings_for_all_chunks` の処理を確認。 |
| **結果** | **OK**（コード上は仕様どおり） |
| **補足** | • `--all`: `rebuild_embeddings_for_all_chunks()` を呼び、updated / failed を表示。• `--source_id=N`: 指定 Source の chunk のみ再生成。• 成功時は `_save_chunk_embedding` により embedding / embedding_model / embedding_updated_at が更新される。失敗時は embedding は null のまま。• **実行確認**: `python manage.py rebuild_knowledge_embeddings --all` を実行し、標準出力と DB の embedding_updated_at を確認すること。 |
| **実行コマンド例** | `python manage.py rebuild_knowledge_embeddings --all`<br>`python manage.py rebuild_knowledge_embeddings --source_id=1` |

### 2-3. 管理画面アクション確認

| 項目 | 内容 |
|------|------|
| **実施内容** | KnowledgeSourceAdmin の「選択したソースの chunk embedding を再生成」、KnowledgeChunkAdmin の「選択した chunk の embedding を再生成」の実装を確認。 |
| **結果** | **OK**（実装あり） |
| **補足** | • いずれも `rebuild_embeddings_for_source` / `rebuild_embedding_for_chunk` を呼び、message_user で件数を表示。• **実行確認**: 管理画面で対象を選択し、アクション実行後にエラーが出ないこと・embedding 列が ○ になることを確認すること。 |

---

## 3. embedding provider 確認

### 3-1. provider 設定確認

| 項目 | 内容 |
|------|------|
| **実施内容** | settings の EMBEDDING_PROVIDER / OLLAMA_EMBED_MODEL / EMBEDDING_DIMENSIONS、factory の get_embedding_provider を確認。 |
| **結果** | **OK** |
| **補足** | • EMBEDDING_PROVIDER 既定 "ollama"。• OLLAMA_EMBED_MODEL 既定 "nomic-embed-text"。• EMBEDDING_DIMENSIONS 既定 768。• factory は provider 名で OllamaEmbeddingProvider を返し、model_name / dimensions はプロバイダから取得可能。 |

### 3-2. 単体埋め込み確認

| 項目 | 内容 |
|------|------|
| **実施内容** | OllamaEmbeddingProvider.embed_text の入力チェック・戻り値・例外処理を確認。 |
| **結果** | **OK**（仕様どおり） |
| **補足** | • 空文字や未入力は `return None`。• 成功時は `[float, ...]`（長さ = dimensions）。• 例外時は `return None`（例外は握りつぶし、呼び出し側で fallback 可能）。• **実行確認**: Django shell で `from core.embeddings import embed_text; embed_text("料金プランを教えて")` を実行し、長さ 768 のリストが返ることを確認すること（Ollama 起動・nomic-embed-text pull 済みが前提）。 |

---

## 4. vector search 動作確認

### 4-1. 類似検索の単体確認

| 項目 | 内容 |
|------|------|
| **実施内容** | search_similar_chunks（CosineDistance、order_by distance, id）、select_relevant_chunks_by_vector（embed 失敗で None）のロジックを確認。 |
| **結果** | **OK**（実装は期待どおり） |
| **補足** | • query_embedding で CosineDistance を annotate し、distance 昇順で top_n 件取得。similarity = 1 - distance。• 「料金プランを教えて」で料金関連 chunk が上位になるかは、実際の embedding と chunk 内容に依存。• **実行確認**: embedding 投入後、preview API で query=料金プラン を送り、selected_chunks の similarity とタイトルを確認すること。 |

### 4-2. source 範囲制限確認

| 項目 | 内容 |
|------|------|
| **実施内容** | preview と chat で「どの source を渡しているか」を確認。 |
| **結果** | **OK** |
| **補足** | • preview: `app.knowledge_sources.filter(is_active=True).exclude(content="")` で**そのアプリに紐づく** source のみ取得し、get_active_chunks_for_sources(sources) / select_relevant_chunks_by_vector(sources, query) に渡している。• chat: get_active_knowledge_sources_for_room(room) で room.ai_app に紐づく source のみ取得。• search_similar_chunks は source_ids で filter するため、他アプリの knowledge は混ざらない。 |

---

## 5. preview API 確認

### 5-1. vector 成功ケース

| 項目 | 内容 |
|------|------|
| **実施内容** | knowledge_context_preview の「chunks あり & vector_result が非空」の分岐を確認。 |
| **結果** | **OK** |
| **補足** | • search_mode / search_type が "vector"。• selected_chunks に id, knowledge_source_id, knowledge_source_title, chunk_index, similarity。• rendered_context は render_knowledge_context_from_chunks の戻り値（[KNOWLEDGE] 形式）。• **API 例**: `GET /api/ai-apps/<slug>/knowledge-context-preview/?query=料金プランを教えて`（認証ヘッダ必要） |

### 5-2. keyword fallback ケース

| 項目 | 内容 |
|------|------|
| **実施内容** | chunks ありかつ vector_result が None/空のときの分岐を確認。 |
| **結果** | **OK** |
| **補足** | • search_mode / search_type が "keyword"。• selected_chunks に score（整数）。• rendered_context はキーワードで選んだ chunk で組み立て。• vector が使えない（embed 失敗・Ollama 落ち・embedding 未整備）場合はこの分岐になる。 |

### 5-3. source fallback ケース

| 項目 | 内容 |
|------|------|
| **実施内容** | chunks が空（chunk 未生成）のときの分岐を確認。 |
| **結果** | **OK** |
| **補足** | • search_mode / search_type が "source"。• selected_chunks は []。• selected_knowledge_sources に id, title, score。• rendered_context は source の content を従来形式で連結。 |

### 5-4. no context ケース

| 項目 | 内容 |
|------|------|
| **実施内容** | chunk ありだが vector も keyword もヒット 0 のとき、および source なしのときの挙動を確認。 |
| **結果** | **OK**（軽微な表記の差あり） |
| **補足** | • **chunk あり・ヒット 0**: preview では keyword 分岐に入り、selected_chunks=[], rendered_context="" で search_mode "keyword" が返る。chat では render_knowledge_context が ("", "none") を返す。• **source なし**: preview では sources=[] のため chunks=[] となり source 分岐には入らず、その前の chunks が空の分岐で selected_with_scores も空になる可能性あり。コード上は chunks が空なので source 分岐に入り、sources が空なら selected_with_scores が空で rendered_context は空。• 不要な [KNOWLEDGE] は生成されない（空なら追加しない）。• **改善候補**: preview で「chunk はあるがヒット 0」のときに search_mode を "none" にするかは検討の余地あり（現状は "keyword" のまま）。 |

---

## 6. chat 実行時の messages 確認

### 6-1. PromptProfile + Knowledge の順序

| 項目 | 内容 |
|------|------|
| **実施内容** | build_llm_messages の messages 構築順を確認。 |
| **結果** | **OK** |
| **補足** | • 1. build_system_prompt_for_room(room) → system。• 2. render_knowledge_context(room) の content → system。• 3. room.messages の user/assistant 履歴。• 既存仕様どおりの順序が維持されている。 |

### 6-2. vector ヒット時

| 項目 | 内容 |
|------|------|
| **実施内容** | render_knowledge_context が vector_result を採用する分岐と、render_knowledge_context_from_chunks に渡す内容を確認。 |
| **結果** | **OK** |
| **補足** | • select_relevant_chunks_by_vector が 1 件以上返すと、その (chunk, similarity) リストで [KNOWLEDGE] を組み立て、meta の knowledge_search_mode は "vector"。• **実行確認**: embedding 投入済みルームで発話し、Execution.result.knowledge_search_mode が "vector" であることと、LLM に渡る system に [KNOWLEDGE] が含まれることを確認すること。 |

### 6-3. fallback 時

| 項目 | 内容 |
|------|------|
| **実施内容** | vector が None/空のときの keyword 分岐、keyword もヒットなしのときの空 context を確認。 |
| **結果** | **OK** |
| **補足** | • vector 失敗 → select_relevant_knowledge_chunks で keyword 検索。ヒットありなら "keyword"、ヒットなしなら "" と "none"。• どちらもダメなときは knowledge_content が空になり、messages に [KNOWLEDGE] は追加されない。 |

### 6-4. 回答品質の目視確認

| 項目 | 内容 |
|------|------|
| **実施内容** | コード上は「選ばれた chunk だけが context に入る」設計であることを確認。品質の目視は実行環境依存。 |
| **結果** | **要確認（実行環境で要検証）** |
| **補足** | • 実機で、ナレッジありルームとナレッジなしルームで同じ質問をし、応答の差を確認すること。• 無関係なナレッジが混ざらないかは、query と選ばれている chunk の対応を preview で確認するとよい。 |

---

## 7. 互換性確認

### 7-1. 既存 API を壊していないか

| 項目 | 内容 |
|------|------|
| **実施内容** | AppDefinition / KnowledgeSource / chat / provider / prompt profile の API とシリアライザの変更有無を確認。 |
| **結果** | **OK** |
| **補足** | • AppDefinition: knowledge-context-preview は拡張のみ。既存フィールド・一覧・詳細は変更なし。• KnowledgeSource: シリアライザに chunk_count / chunks を追加したが、既存フィールドはそのまま。• chat: send_message_and_generate_reply の戻り値は従来どおり。build_llm_messages の戻りが (messages, meta) に変わったが、呼び出し元は send_message_and_generate_reply のみでそこで unpack している。• Provider / PromptProfile: 変更なし。 |

### 7-2. embedding 未投入時の互換性

| 項目 | 内容 |
|------|------|
| **実施内容** | embedding が null の chunk が存在するときの挙動を確認。 |
| **結果** | **OK** |
| **補足** | • search_similar_chunks は `.exclude(embedding__isnull=True)` のため、embedding 未投入の chunk は vector 検索対象外。• select_relevant_chunks_by_vector が None または空になると、直後に select_relevant_knowledge_chunks（キーワード検索）が使われる。• よって embedding が無くても keyword で従来どおり動く。vector 必須にはなっていない。 |

---

## 8. ログ / 可観測性の確認

### 8-1. search_mode が追えるか

| 項目 | 内容 |
|------|------|
| **実施内容** | preview の search_mode と、Execution.result への knowledge_search_mode 保存を確認。 |
| **結果** | **OK** |
| **補足** | • preview: レスポンスに search_type / search_mode が含まれる。• chat 実行後: Execution の result に knowledge_search_mode が入る（finalize_execution_success に渡す result に meta をマージしている）。• Execution 詳細 API で result を取得すれば、どのモードで knowledge を取得したか追える。 |

### 8-2. エラー時の見え方

| 項目 | 内容 |
|------|------|
| **実施内容** | embed 失敗・vector 失敗・pgvector 未有効・knowledge 未設定時の挙動を確認。 |
| **結果** | **OK**（フォールバックで握りつぶし。要ログ強化は別途検討） |
| **補足** | • embedding provider 失敗: embed_text が None を返し、select_relevant_chunks_by_vector が None → keyword fallback。例外は外に出ない。• vector search 失敗: try/except で None を返し keyword fallback。• pgvector 未有効: migration または check_pgvector で失敗。DB エラーはそのまま出る。• knowledge 未設定: context 空・search_mode "none"。• **改善候補**: embed 失敗や vector 検索失敗をログに出すと、運用時に原因追いやすい。 |

---

## 9. チューニング確認

### 9-1. 定数の妥当性

| 項目 | 内容 |
|------|------|
| **実施内容** | RAG_VECTOR_TOP_K / RAG_MAX_CONTEXT_CHARS / RAG_KEYWORD_FALLBACK_ENABLED の初期値と参照箇所を確認。 |
| **結果** | **OK**（現実的な初期値） |
| **補足** | • RAG_VECTOR_TOP_K=10: 類似検索の上位件数。5〜10 程度で十分なことが多い。• RAG_MAX_CONTEXT_CHARS=12000: knowledge の最大文字数。MAX_KNOWLEDGE_CONTEXT_CHARS と合わせて 12000 を使用。• RAG_KEYWORD_FALLBACK_ENABLED=True: 将来の無効化用。現状コードでは未使用（常に fallback する）。• knowledge 件数・文字数制限は MAX_KNOWLEDGE_SOURCES_CANDIDATES / MAX_KNOWLEDGE_CHUNKS_CANDIDATES / MAX_KNOWLEDGE_CONTEXT_CHARS で制御されており、極端な値にはなっていない。 |

### 9-2. 実運用の初期推奨値

| 項目 | 内容 |
|------|------|
| **実施内容** | 現時点で妥当な初期設定を提案。 |
| **結果** | **OK**（推奨値を記載） |
| **補足** | • **RAG_VECTOR_TOP_K**: 5〜10（既定 10）。厳選したい場合は 5。• **RAG_MAX_CONTEXT_CHARS**: 12000（既定のまま）。LLM の context 枠に合わせて 8000〜15000 で調整可。• **EMBEDDING_DIMENSIONS**: 768（nomic-embed-text 等）。モデル変更時は合わせること。• 用途別: 会話支援なら TOP_K=5〜7、 FAQ 多めなら 8〜10。 |

---

## 10. 動作確認の総合まとめ

### 10-1. 結論

- **フェーズ7 最小実装は、コード・設計の範囲では実用確認 OK と判断できる。**
- **未確認・要実行環境確認の箇所**:
  - 実際の DB での `migrate` / `check_pgvector` の成功。
  - Ollama 稼働下での `rebuild_knowledge_embeddings --all` と embedding の格納。
  - 実 API での preview の 4 パターン（vector / keyword / source / no context）のレスポンス確認。
  - 実チャット送信時の messages 内容と Execution.result.knowledge_search_mode の確認。
  - 管理画面での embedding 再生成アクションの動作。

### 10-2. 判定

**軽微修正後に完了**（コード上は問題なし。実行環境での確認と、必要に応じたログ・preview の search_mode 表記の調整で完了とみなせる）

- コード・migration・設定・フローは期待どおり。
- 実行環境で「1. pgvector 確認 → 2. embedding 一括投入 → 3. preview 各ケース → 4. チャット送信と Execution 確認」を行えば、フェーズ7 動作確認完了とできる。

### 10-3. 次にやるべきこと（優先順）

1. **実行環境での動作確認**  
   Docker または手元で DB + アプリ + Ollama を起動し、上記「未確認」項目を実施する。runbook（phase7-verification.md）に沿って進める。

2. **embedding 失敗・vector 失敗のログ**  
   運用で原因を追いやすくするため、embed_text 失敗時や select_relevant_chunks_by_vector 内の例外を logger.warning などで記録する。

3. **preview の search_mode 表記の統一（任意）**  
   chunk はあるがヒット 0 のときに search_mode を "none" にするか検討（現状は "keyword" + selected_chunks=[]）。

4. **OpenAI embedding provider の追加（将来）**  
   本番で Ollama に依存しない選択肢として、core/embeddings に OpenAI を追加し、EMBEDDING_PROVIDER で切替可能にする。

5. **RAG 定数の env 化の徹底**  
   RAG_VECTOR_TOP_K / RAG_MAX_CONTEXT_CHARS は既に settings で読んでいる。本番用に env で上書きできることを runbook に明記する。

---

## 実施した確認項目一覧（省略なし）

| # | 項目 | 結果 |
|---|------|------|
| 1-1 | vector 拡張が有効か | OK（コード・構成）。実行は要確認。 |
| 1-2 | embedding 関連カラム確認 | OK |
| 2-1 | chunk が存在するか | OK（ロジック）。実行は要確認。 |
| 2-2 | embedding 一括再生成 | OK（コード）。実行は要確認。 |
| 2-3 | 管理画面アクション | OK（実装あり）。実行は要確認。 |
| 3-1 | provider 設定確認 | OK |
| 3-2 | 単体埋め込み確認 | OK（仕様）。実行は要確認。 |
| 4-1 | 類似検索の単体確認 | OK（実装）。実行は要確認。 |
| 4-2 | source 範囲制限 | OK |
| 5-1 | preview vector 成功 | OK |
| 5-2 | preview keyword fallback | OK |
| 5-3 | preview source fallback | OK |
| 5-4 | preview no context | OK（軽微な表記の差あり） |
| 6-1 | messages 順序 | OK |
| 6-2 | chat vector ヒット時 | OK（コード）。実行は要確認。 |
| 6-3 | chat fallback 時 | OK |
| 6-4 | 回答品質目視 | 要確認（実行環境） |
| 7-1 | 既存 API 互換 | OK |
| 7-2 | embedding 未投入時互換 | OK |
| 8-1 | search_mode 追跡 | OK |
| 8-2 | エラー時の見え方 | OK（ログ強化は別途推奨） |
| 9-1 | 定数妥当性 | OK |
| 9-2 | 初期推奨値 | OK（記載済み） |

---

## 変更履歴

| 日付 | 変更点 |
|------|--------|
| 2025-03-09 | 新規作成。フェーズ7 動作確認結果を項目別に整理。 |
