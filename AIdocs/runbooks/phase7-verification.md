# フェーズ7 本格RAG 動作確認・安定化

新機能追加ではなく、実装した最小RAGが期待通り動くことを確認する手順と、ケース別挙動のまとめ。

---

## 1. pgvector の有効化確認

### 1.1 Docker 利用時

- **イメージ**: `docker-compose.yml` の db は `pgvector/pgvector:pg16` を使用する。
- **init**: `docker/postgres/init/01-pgvector.sql` で `CREATE EXTENSION IF NOT EXISTS vector;` を実行（初回起動時のみ）。
- **手順**:
  1. `docker compose up -d db` で DB 起動（既存 volume がある場合は init はスキップされる場合あり）。
  2. 新規 volume で起動する場合: `docker compose down -v` ののち `docker compose up -d db` で init が実行される。
  3. migration: `docker compose exec web python manage.py migrate knowledge` で 0003（VectorExtension + embedding）, 0004 を適用。
- **確認**:
  - DB に入り拡張を確認:
    ```bash
    docker compose exec db psql -U platform -d platform -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
    ```
  - 期待: 1行 `vector` が返る。
  - 既存の `postgres:16-alpine` から乗り換えた場合、volume を消さないと init は実行されない。その場合は手動で:
    ```bash
    docker compose exec db psql -U platform -d platform -c "CREATE EXTENSION IF NOT EXISTS vector;"
    ```

### 1.2 手元 PostgreSQL 利用時

- 拡張がインストールされていること（パッケージまたはソースビルド）を確認。
- 有効化: `psql -U ... -d platform -c "CREATE EXTENSION IF NOT EXISTS vector;"`
- 続けて `python manage.py migrate knowledge` を実行。

### 1.3 確認用コマンド（Django）

- **実行環境**: `manage.py` は Django 設定を読み込むため、Celery 等の依存が入った環境で実行する（例: `pip install -r requirements.txt` 済み、または Docker 内 `docker compose exec web python manage.py ...`）。
- バックエンドディレクトリで:
  ```bash
  python manage.py check_pgvector
  ```
- **成功時**: 「pgvector 拡張: 有効」「KnowledgeChunk.embedding: 利用可能」と表示。exit 0。
- **失敗時**: メッセージを確認し、拡張の有効化または migration を実施。

### 1.4 その他の確認（任意）

- Extension 一覧: `SELECT * FROM pg_extension WHERE extname = 'vector';`
- カラム確認: `\d knowledge_knowledgechunk` で `embedding` (vector型) があること。

---

## 2. 既存 KnowledgeChunk への embedding 一括投入

### 2.1 前提

- Ollama が起動しており、embedding 用モデル（例: `nomic-embed-text`）が pull 済みであること。
  - `ollama pull nomic-embed-text`
- DB の migration 0003, 0004 が適用済みであること。

### 2.2 手順

```bash
# 全 chunk の embedding を再生成
python manage.py rebuild_knowledge_embeddings --all
```

- 成功時: `Embedding 再生成: updated=N, failed=M` と表示。
- 指定 Source のみ: `python manage.py rebuild_knowledge_embeddings --source_id=1`

### 2.3 確認

- 管理画面の KnowledgeChunk 一覧で「embedding」列が ○ になっていること。
- または DB: `SELECT id, embedding_model, embedding_updated_at FROM knowledge_knowledgechunk WHERE embedding IS NOT NULL LIMIT 5;`

---

## 3. preview API で vector / keyword / source / none の挙動確認

### 3.1 対象 API

- `GET /api/ai-apps/<slug>/knowledge-context-preview/?query=<クエリ>`
- 認証: 必要（トークン等）

### 3.2 ケース別の期待挙動

| ケース | 条件 | search_mode | selected_chunks | 備考 |
|--------|------|-------------|-----------------|------|
| **vector** | アプリに紐づく chunk が存在し、embedding が入っており、クエリの embedding 取得成功かつ類似 chunk が 1 件以上 | `"vector"` | 各要素に `similarity`（0〜1） | 意味検索で選ばれた chunk |
| **keyword** | chunk はあるが vector が失敗 or 0 件（embedding 未整備・Ollama 落ち・クエリ無し等） | `"keyword"` | 各要素に `score`（整数） | キーワードスコアで選ばれた chunk |
| **source** | アプリに紐づく chunk が 1 件もない（KnowledgeSource のみある）かつキーワードで source にヒットあり | `"source"` | `[]` | `selected_knowledge_sources` に source 単位でスコア付き |
| **none** | chunk はあるが vector も keyword もヒット 0 / source のみでヒット 0 / アプリに source が無い | `"none"` | `[]` | `rendered_context` は空。preview では search_mode を `"none"` に統一して返す |

### 3.3 確認手順（例）

1. **vector を期待**: アプリにナレッジを紐づけ、chunk を再構築し、embedding を一括投入したうえで、`?query=料金` などで preview を呼ぶ。レスポンスの `search_mode` が `"vector"`、`selected_chunks` に `similarity` があること。
2. **keyword を期待**: Ollama を止めるか、embedding モデルを外す。同じ preview を呼ぶ。`search_mode` が `"keyword"`、`selected_chunks` に `score` があること（chunk がある場合）。
3. **source を期待**: アプリのナレッジを一度全て外し、source だけ紐づけて chunk を削除した状態（または chunk 未生成の source のみ）で、クエリにヒットする語を入れて preview。`search_mode` が `"source"`、`selected_knowledge_sources` が返ること。
4. **none を期待**: chunk はあるがクエリが無関係で vector/keyword ともにヒット 0 のとき、または source のみでヒット 0 のとき。`search_mode` が `"none"`、`selected_chunks`/`selected_knowledge_sources` が空、`rendered_context` が `""` であること。

---

## 4. 実チャットで knowledge 注入結果の確認

### 4.1 流れ

- ユーザーがルームにメッセージを送信 → `send_message_and_generate_reply` → `build_llm_messages(room)` → `render_knowledge_context(room)` で context と search_mode を取得 → LLM に system として [KNOWLEDGE] を渡す。
- Execution の `result` に `knowledge_search_mode` が入る（成功時）。

### 4.2 確認ポイント

- ルームに ai_app を紐づけ、そのアプリにナレッジ（chunk + embedding）を設定した状態で発話する。
- 返答内容がナレッジを反映していること（文言や事実が [KNOWLEDGE] 由来であること）。
- Execution 詳細（API または管理画面）で `result.knowledge_search_mode` が `"vector"` または `"keyword"` など期待どおりであること。

### 4.3 ケース別

| search_mode | 意味 |
|-------------|------|
| **vector** | クエリの embedding で類似 chunk を取得し、それを [KNOWLEDGE] として注入した。 |
| **keyword** | vector が使えず、キーワードスコアで選んだ chunk を注入した。 |
| **source** | chunk が無く、source 全文で選んだものを注入した。 |
| **none** | 候補が無いか、スコアで 1 件も選ばれず、knowledge context は付けていない。 |

---

## 5. RAG_VECTOR_TOP_K / RAG_MAX_CONTEXT_CHARS の初期チューニング

### 5.1 設定場所

- `config/settings/base.py`（および env）
  - `RAG_VECTOR_TOP_K`: 類似検索で返す最大 chunk 数（既定 10）
  - `RAG_MAX_CONTEXT_CHARS`: knowledge context の最大文字数（既定 12000）

### 5.2 運用の目安

- **RAG_VECTOR_TOP_K**: 小さいほど厳選・トークン節約、大きいほど取りこぼし減。まずは 5〜10 で試し、返答の網羅性と長さを見て調整。
- **RAG_MAX_CONTEXT_CHARS**: LLM の context 枠に合わせて調整。12000 はおおよそ 3k トークン前後を想定。

### 5.3 変更方法

- env で上書き: `RAG_VECTOR_TOP_K=5`, `RAG_MAX_CONTEXT_CHARS=10000` など。
- 変更後はアプリ再起動（または設定の再読込）が必要。

---

## 6. Execution への search_mode 記録

- 実装済み: チャット送信で LLM 成功時、`build_llm_messages` が返す `meta["knowledge_search_mode"]` を `result` にマージし、`finalize_execution_success` で Execution の `result` に保存している。
- 確認: Execution の `result` JSON に `knowledge_search_mode`: `"vector"` | `"keyword"` | `"source"` | `"none"` が含まれること。

---

## 7. ケース別挙動まとめ（一覧）

| 状況 | search_mode | knowledge context | 備考 |
|------|-------------|-------------------|------|
| アプリに source なし | none | 空 | 注入なし |
| source あり・chunk なし | source | source 単位で選択した本文 | 従来どおり |
| chunk あり・embedding あり・vector 成功・ヒットあり | vector | 類似 chunk を [KNOWLEDGE] で注入 | 意味検索 |
| chunk あり・embedding あり・vector 失敗 or 0件 | keyword | キーワードで選んだ chunk を注入 | fallback |
| chunk あり・embedding なし | keyword | キーワードで選んだ chunk を注入 | vector はスキップ |
| chunk あり・vector も keyword もヒットなし | none | 空 | ノイズなし |

---

## 実行環境での検証チェックリスト（フェーズ7 完了判定用）

実行環境（Docker または deps 導入済み）で以下を順に実施し、すべて成功すればフェーズ7 検証完了とする。

| # | 実施内容 | コマンド / 操作 | 成功条件 |
|---|----------|-----------------|----------|
| 1 | pgvector 有効化確認 | `python manage.py check_pgvector`（backend で実行） | exit 0、pgvector 有効・embedding 利用可能と表示 |
| 2 | embedding 一括投入 | `python manage.py rebuild_knowledge_embeddings --all` | updated/failed が表示され、updated ≥ 1 または chunk が無い場合は 0 でも可 |
| 3 | preview API | `GET .../knowledge-context-preview/?query=...` で vector/keyword/source/none を切り替えて呼ぶ | search_mode と selected_chunks / selected_knowledge_sources / rendered_context が期待どおり |
| 4 | 実チャット | ルームでメッセージ送信 | Execution.result.knowledge_search_mode が vector/keyword/source/none のいずれかで保存されている |

- embedding / vector 失敗時は `core.embeddings.ollama` および `apps.knowledge.services` で warning ログが出力される（ログ強化済み）。

---

## 変更履歴

| 日付 | 変更点 |
|------|--------|
| 2025-03-09 | 新規作成。pgvector 確認・embedding 一括・preview/chat 確認・RAG 定数・Execution 記録を整理 |
| 2025-03-09 | 実行環境の前提（Celery 等）・検証チェックリスト追加。preview のヒット 0 時 search_mode "none" 統一を反映 |
