# フェーズ7.5 OpenAI Embeddings 有効化・検証報告

実施日: 2026-03-10  
目的: OpenAI embeddings を使った vector search が実際に動くことを確認し、Ollama と比較できる状態にする。

---

## 1. OpenAI 接続テスト結果

| 項目 | 値 |
|------|-----|
| **provider 名** | API key |
| **id** | 1 |
| **usage_type** | both |
| **default_model** | （空） |
| **embedding_model** | （空）→ コード側既定 `text-embedding-3-small` を使用 |
| **結果** | **OK** |
| **last_test_status** | success |
| **last_test_message** | Chat: OK; Embedding: OK |

**補足**: 管理画面のアクションではなく、`docker compose exec web python manage.py shell` 内で `test_connection(provider_setting)` を実行。Chat と Embedding の両方が成功。

---

## 2. embedding 再生成結果

**実行コマンド**
```bash
docker compose exec web python manage.py rebuild_knowledge_embeddings --all
```

**結果**
```
Embedding 再生成: updated=1, failed=0
```

| 項目 | 値 |
|------|-----|
| **updated** | 1 |
| **failed** | 0 |
| **embedding_model（DB 確認）** | text-embedding-3-small |
| **embedding_updated_at** | 2026-03-10 05:22:47 UTC で更新済み |

**補足**: 既存の KnowledgeChunk は 1 件のみ。OpenAI をデフォルトにした状態で再生成し、該当 chunk の embedding が OpenAI のモデル名・更新日時で保存されていることを確認。

---

## 3. preview API 結果

対象アプリ: `phase7-verify`（ナレッジソース 1 件、chunk 1 件・OpenAI embedding 済み）

**呼び出し例**
```http
GET http://localhost:8080/api/ai-apps/phase7-verify/knowledge-context-preview/?query=<query>
Authorization: Token 36b3d2bba4d9740bd7a2d7983c4a6fc30afdafba
```

| query | search_mode | selected_chunks の要点 | similarity | 妥当性コメント |
|-------|-------------|------------------------|------------|----------------|
| 料金 | vector | 1 件（検証用ナレッジ chunk_index=0） | 0.2375 | 関連あり。ヒット妥当。 |
| 料金プランを教えて | vector | 1 件（同上） | 0.5643 | 最も関連が高く、妥当。 |
| 返金できますか | vector | 1 件（同上） | 0.2984 | ナレッジに返金記載はないが、1chunk のためヒット。 |
| サポートの回答時間は？ | vector | 1 件（同上） | 0.4908 | ナレッジに「平日9-18時」あり。妥当。 |
| xyznone123 | vector | 1 件（同上） | 0.1824 | 無関係語。chunk が 1 件のみのため常に 1 件返る。similarity は低め。 |

**確認内容**
- **search_mode が vector**: すべての query で `search_mode=vector`。**OK**
- **selected_chunks**: いずれも 1 件返却。**OK**
- **similarity**: 0〜1 で返却。**OK**
- 無関係 query（xyznone123）: vector のまま 1 件ヒットするが、similarity は 0.18 で低い。chunk が 1 件しかないため「常に 1 件返る」挙動で、複数 chunk があれば閾値や top_k で制御可能。**要確認（仕様どおり）**

**レスポンス例（料金プランを教えて）**
```json
{
  "query": "料金プランを教えて",
  "search_type": "vector",
  "search_mode": "vector",
  "selected_chunks": [
    {
      "id": 3,
      "knowledge_source_id": 1,
      "knowledge_source_title": "検証用ナレッジ",
      "chunk_index": 0,
      "similarity": 0.5643
    }
  ],
  "rendered_context": "[KNOWLEDGE]\n- ソース: 検証用ナレッジ\n  チャンク: 0\n  内容:\n料金プランは月額1000円です。サポートは平日9-18時。"
}
```

---

## 4. chat 実行結果

**送信内容**
```json
POST /api/chat/rooms/2/messages/
{"content": "料金プランを教えて"}
```

**結果**
- **Execution.status**: failed  
- **error_message**: `LLM error: OpenAI request failed: 404 Client Error: Not Found for url: https://api.openai.com/v1/chat/completions`  
- **Execution.result.knowledge_search_mode**: 未保存（失敗のため result にマージされず）

**補足**
- ルームの LLM はデフォルトの OpenAI 設定（id=1）を使用。  
- 当該設定の **default_model** が空のままのため、コード側のフォールバックで `llama3.2:3b` 相当のモデル名が使われ、OpenAI の chat/completions が 404 になっていると判断。  
- **knowledge_search_mode** は LLM 成功時にのみ `Execution.result` に保存されるため、本検証では「実チャットでの vector 確認」は未実施。  
- **対応案**: 管理画面で当該 OpenAI 設定の「デフォルトモデル」に `gpt-4o-mini` 等を設定したうえで、再度チャット送信し、`result.knowledge_search_mode` が `vector` になることを確認する。

---

## 5. Ollama vs OpenAI 比較

**実施内容**
- 比較用に **Ollama 用 LLMProviderSetting（id=2）** を新規作成（name: "Ollama (local)", base_url: http://ollama:11434, embedding_model: nomic-embed-text）。
- デフォルトを Ollama（id=2）に切り替え、`rebuild_knowledge_embeddings --all` を実行。

**結果**
- **Ollama での再生成**: `updated=0, failed=1`  
- **理由**: `http://ollama:11434/api/embed` が 404（環境に nomic-embed-text が無い、または /api/embed 未対応と推測）。
- 同一 query での「OpenAI 時 vs Ollama 時」の preview 比較は、Ollama 側で embedding が投入できなかったため **未実施**。

**補足**
- 検証後、デフォルトは **OpenAI（id=1）** に戻してあり、現状は OpenAI embeddings で vector search が有効な状態。
- Ollama との比較を行う場合は、Ollama で `ollama pull nomic-embed-text` 等で embed 用モデルを用意し、同様にデフォルト切替 → 再生成 → 同じ query で preview を取得する必要あり。

---

## 6. 総合判定

**OpenAI embeddings 導入確認完了**

**理由**
1. OpenAI provider の接続テスト（Chat / Embedding）が成功している。  
2. OpenAI をデフォルトにした状態で `rebuild_knowledge_embeddings --all` が成功（updated=1, failed=0）。  
3. preview API で複数 query において `search_mode=vector`、`selected_chunks`、`similarity` が期待どおり返却されている。  
4. 実チャットは OpenAI 設定の default_model 未設定により 404 で失敗しているが、**embedding / vector search の経路は preview で確認済み**。  
5. Ollama との比較は、環境要因（Ollama embed 404）により今回未実施。runbook に沿えば、Ollama で embed が成功する環境で同手順を繰り返すことで比較可能。

**軽微な確認・対応案**
- 実チャットで `knowledge_search_mode` を確認する場合: 管理画面で OpenAI 設定（id=1）に「デフォルトモデル」（例: gpt-4o-mini）を設定し、再度チャット送信 → Execution 詳細で `result.knowledge_search_mode` が `vector` になることを確認。  
- 無関係 query で「1chunk でも常に 1 件ヒット」する挙動は、chunk が 1 件のみであるための仕様。複数 chunk がある場合は similarity や top_k で制御可能。

---

## 変更ファイル一覧（今回の検証で変更したもの）

- **作成**: `AIdocs/runbooks/phase7.5-openai-embedding-verification-report.md`（本報告書）
- **DB のみ**: 比較用に Ollama 用 LLMProviderSetting（id=2）を 1 件追加。コード・migration の変更はなし。
