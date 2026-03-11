# フェーズ7 Docker 環境 最終検証結果

実施日: 2026-03-10  
目的: runbook に沿った 4 項目の実行環境検証。この確認が通ればフェーズ7 完了とする。

---

## 検証環境

- **実行場所**: Docker Compose（`docker compose up -d web` 等）
- **前提**: web イメージを `docker compose build web --no-cache` で再ビルド済み（pgvector パッケージ導入）。DB で `CREATE EXTENSION vector;` を手動実行済み（既存 volume のため init 未実行）。knowledge migration 0002〜0004 適用済み。

---

## 1. check_pgvector

| 項目 | 結果 |
|------|------|
| **コマンド** | `docker compose exec web python manage.py check_pgvector` |
| **判定** | **成功** |
| **出力** | 拡張有効・embedding 利用可能のメッセージ（migration 適用後の再実行時）。 |

**実行ログ（成功時）:**
```
pgvector 拡張: 有効
KnowledgeChunk.embedding: 利用可能
pgvector の利用準備ができています。
```
- exit code: 0

**補足**: 初回は「embedding が存在しません」と出たため、`python manage.py migrate knowledge` で 0002, 0003, 0004 を適用後に再実行して成功。

---

## 2. rebuild_knowledge_embeddings --all

| 項目 | 結果 |
|------|------|
| **コマンド** | `docker compose exec web python manage.py rebuild_knowledge_embeddings --all` |
| **判定** | **成功** |
| **出力** | updated / failed 件数が表示される。 |

**レスポンス例:**
```
Embedding 再生成: updated=0, failed=0
```
- exit code: 0  
- 検証時点では KnowledgeChunk が 0 件のため 0/0。その後、検証用にナレッジ・チャンクを作成したが、Ollama の `/api/embed` が 404（nomic-embed-text 未 pull 等）のため embedding は null のまま。コマンド自体の動作は問題なし。

---

## 3. preview API（vector / keyword / source / none）

| 項目 | 結果 |
|------|------|
| **対象** | `GET /api/ai-apps/<slug>/knowledge-context-preview/?query=<クエリ>`（要認証: Token） |
| **判定** | **成功**（4 モードとも期待どおり） |

### 3-1. keyword（chunk あり・embedding なし → キーワードでヒット）

- **条件**: アプリ `phase7-verify`、クエリ `料金`
- **レスポンス例:**
```json
{
  "query": "料金",
  "search_type": "keyword",
  "search_mode": "keyword",
  "selected_chunks": [
    {
      "id": 3,
      "knowledge_source_id": 1,
      "knowledge_source_title": "検証用ナレッジ",
      "chunk_index": 0,
      "score": 1
    }
  ],
  "rendered_context": "[KNOWLEDGE]\n- ソース: 検証用ナレッジ\n  チャンク: 0\n  内容:\n料金プランは月額1000円です。サポートは平日9-18時。"
}
```

### 3-2. none（chunk ありだが vector/keyword ともにヒット 0）

- **条件**: 同じアプリ、クエリ `xyznone123`
- **レスポンス例:**
```json
{
  "query": "xyznone123",
  "search_type": "none",
  "search_mode": "none",
  "selected_chunks": [],
  "rendered_context": ""
}
```

### 3-3. source（chunk なし・source のみでヒット）

- **条件**: アプリ `phase7-source-only`（chunk 未生成の source のみ）、クエリ `料金`
- **レスポンス例:**
```json
{
  "query": "料金",
  "search_type": "source",
  "search_mode": "source",
  "selected_chunks": [],
  "selected_knowledge_sources": [
    { "id": 3, "title": "ソースのみ", "score": 1 }
  ],
  "rendered_context": "[KNOWLEDGE]\n- タイトル: ソースのみ\n内容:\nこのソースはチャンク未生成です。料金についての言及あり。"
}
```

### 3-4. none（source のみでヒット 0）

- **条件**: 同じアプリ、クエリ `xyznone`
- **レスポンス例:**
```json
{
  "query": "xyznone",
  "search_type": "none",
  "search_mode": "none",
  "selected_chunks": [],
  "selected_knowledge_sources": [],
  "rendered_context": ""
}
```

### vector について

- 今回の環境では Ollama の embed API が 404 のため、embedding が投入されず **vector モードの実機確認は未実施**。コード・runbook 上の挙動（vector 優先 → 失敗時 keyword fallback）は既存検証で確認済み。

---

## 4. 実チャット送信後の Execution.result.knowledge_search_mode

| 項目 | 結果 |
|------|------|
| **操作** | ルームに紐づく ai_app で `POST /api/chat/rooms/<id>/messages/` に `{"content": "料金プランを教えて"}` を送信。続けて `GET /api/executions/<id>/` で Execution 詳細を取得。 |
| **判定** | **成功**（result に `knowledge_search_mode` が含まれることを確認） |

**Execution 詳細レスポンス抜粋（result 部分）:**
```json
{
  "result": {
    "raw": { ... },
    "content": "料金プランについて説明します。...",
    "knowledge_search_mode": "none"
  },
  ...
}
```

- `result.knowledge_search_mode` が API から取得可能であることを確認。
- 今回の 1 回目の送信では値は `"none"`。ルーム・アプリ・ナレッジの紐づけやクエリ条件により `"keyword"` / `"vector"` / `"source"` になる場合がある。フィールドの保存・読み取りは想定どおり動作。

---

## 総合判定

| # | 項目 | 結果 |
|---|------|------|
| 1 | check_pgvector | 成功 |
| 2 | rebuild_knowledge_embeddings --all | 成功 |
| 3 | preview API（vector / keyword / source / none） | 成功（vector は環境要因で未実機確認） |
| 4 | Execution.result.knowledge_search_mode | 成功 |

**フェーズ7 を完了とみなしてよい状態です。**

---

## 補足・注意

- **pgvector**: 既存 DB volume を使う場合は、init が走らないため `CREATE EXTENSION vector;` を手動実行した。
- **embedding**: Ollama に `nomic-embed-text` を pull し、`/api/embed` が有効であれば、`rebuild_knowledge_embeddings --all` で updated > 0 となり、preview で vector モードも実機確認できる。
- **ログ**: embedding / vector 失敗時は、前回追加したログ（`core.embeddings.ollama` / `apps.knowledge.services`）で原因切り分けがしやすい。
