# フェーズ7.5 実装サマリ: OpenAI API キー管理・Embedding 連携

## 変更モデル

**LLMProviderSetting**（`apps/llm_providers/models.py`）

| フィールド | 型 | 説明 |
|------------|-----|------|
| **usage_type** | CharField(max_length=20) | `chat` / `embedding` / `both`。既存レコードは `both` で互換。 |
| **embedding_model** | CharField(max_length=255, blank=True) | Embedding 用モデル。OpenAI: `text-embedding-3-small` 等。Ollama: `nomic-embed-text` 等。 |

- 既存フィールド（api_key, default_model, base_url, last_tested_at 等）は変更なし。
- `api_key_masked()` は従来どおり一覧・詳細でマスク表示。

---

## Migration の有無

**あり**

- `apps/llm_providers/migrations/0002_usage_type_embedding_model.py`
  - `usage_type` 追加（default=`"both"`）
  - `embedding_model` 追加（blank=True）

**実行例（Docker）:**

```bash
docker compose exec web python manage.py migrate llm_providers
```

---

## 管理画面での挙動

- **一覧**: `name`, `provider_type`, **`usage_type`**, `is_active`, `is_default`, `default_model`, **`embedding_model`**, **`api_key_masked`**, `last_test_status`, `updated_at` を表示。API Key はマスクのみ（例: `sk-...xxxx`）。
- **編集フォーム**:
  - **API Key**: `PasswordInput` の「API Key」欄（フォーム上は `api_key_input`）。空のまま保存すると既存キーを維持。新規は空で保存時は未設定。
  - **利用用途**: `usage_type`（Chat のみ / Embedding のみ / Chat と Embedding）。
  - **Embedding モデル**: `embedding_model`（任意。OpenAI なら `text-embedding-3-small` 等）。
- **接続テスト**（アクション「接続テストを実行」または API `POST .../test-connection/`）:
  - `usage_type` が **chat / both** のとき: Chat 疎通を実行。
  - `usage_type` が **embedding / both** かつプロバイダが **OpenAI / OpenAI Compatible / Ollama** のとき: Embedding 疎通も実行。
  - 実行したテストがすべて成功なら `last_test_status=success`、いずれか失敗なら `failed`。結果は `last_tested_at`, `last_test_message` に保存。

---

## OpenAI provider 登録例（管理画面）

1. **LLMプロバイダ設定** → **追加**。
2. 例:
   - 名前: `OpenAI Production`
   - プロバイダ種別: **OpenAI**
   - 利用用途: **Chat と Embedding**
   - Base URL: 空（既定 `https://api.openai.com/v1`）またはカスタム
   - API Key: （PasswordInput に OpenAI API キーを入力）
   - デフォルトモデル: `gpt-4o-mini`（Chat 用）
   - Embedding モデル: `text-embedding-3-small`
   - 有効・デフォルトとして使用 をオンにする場合あり。
3. 保存後、「接続テストを実行」で Chat と Embedding の両方を検証可能。

---

## Embedding 接続テスト例

- **管理画面**: 対象設定を選択 → アクション「接続テストを実行」→ 実行。
- **API**:
  ```http
  POST /api/llm-provider-settings/<id>/test-connection/
  Authorization: ...
  ```
  レスポンス例（成功）:
  ```json
  {
    "success": true,
    "message": "Chat: OK; Embedding: OK",
    "last_tested_at": "2026-03-10T...",
    "last_test_status": "success",
    "last_test_message": "Chat: OK; Embedding: OK"
  }
  ```
- usage_type が **embedding のみ**の場合は Embedding テストのみ実行され、**chat のみ**の場合は Chat テストのみ実行。

---

## 変更ファイル一覧

| ファイル | 変更内容 |
|----------|-----------|
| `apps/llm_providers/models.py` | `UsageType` 追加、`usage_type` / `embedding_model` フィールド追加 |
| `apps/llm_providers/migrations/0002_usage_type_embedding_model.py` | 新規 migration |
| `apps/llm_providers/admin.py` | list_display / list_filter / fieldsets に usage_type, embedding_model 追加 |
| `apps/llm_providers/serializers.py` | 両 Serializer に usage_type, embedding_model 追加。api_key は write_only のまま |
| `apps/llm_providers/services.py` | test_connection を拡張。usage_type に応じて Chat / Embedding テストを実行し結果を保存 |
| `core/embeddings/openai_provider.py` | 新規。OpenAIEmbeddingProvider（/embeddings API） |
| `core/embeddings/factory.py` | get_embedding_provider_from_setting 追加。get_embedding_provider で DB 既定設定・EMBEDDING_PROVIDER 対応 |
| `core/embeddings/__init__.py` | OpenAIEmbeddingProvider, get_embedding_provider_from_setting を export |

---

## 次にやるべき作業（3〜5 個）

1. **実行環境で migration 実行**: `docker compose exec web python manage.py migrate llm_providers` で 0002 を適用し、管理画面で usage_type / embedding_model が表示・保存できることを確認する。
2. **OpenAI 設定で接続テスト**: 管理画面で OpenAI の API キーを登録し、usage_type=both、embedding_model=text-embedding-3-small で「接続テストを実行」し、Chat と Embedding の両方 OK になることを確認する。
3. **Embedding の既定切り替え**: 既定 Embedding に OpenAI を使う場合は、該当 LLMProviderSetting を「デフォルトとして使用」にし、usage_type を both または embedding にする。EMBEDDING_PROVIDER を env で `openai` にしても、DB に is_default な設定があれば DB が優先される。
4. **API Key の暗号化（将来）**: 今回も API Key は DB に平文保存。将来暗号化する場合は `apps/llm_providers/services.py` 等のサービス層で get/set を閉じ、保存前に暗号化・読み込み時に復号する形に差し替えやすい。
5. **OpenAI 1536 次元で使う場合**: 現在 KnowledgeChunk.embedding は 768 次元。OpenAI の既定 1536 次元で使う場合は、migration で VectorField の dimensions を 1536 に変更するか、EMBEDDING_DIMENSIONS=768 のまま OpenAI の `dimensions` パラメータで 768 を指定して既存 DB と互換を保つ（現状は後者で対応可能）。
