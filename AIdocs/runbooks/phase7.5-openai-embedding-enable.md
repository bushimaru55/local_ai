# フェーズ7.5: OpenAI Embedding 有効化と vector search 確認

目的: **OpenAI embeddings を使った vector search が動くことの確認**。API キー登録済みを前提に、接続テスト→有効化→再生成→preview 確認→比較まで実施する。

---

## 前提

- 管理画面で OpenAI の API キーを登録済み（LLMプロバイダ設定に 1 件以上ある）。
- 該当設定で **利用用途** = 「Chat と Embedding」または「Embedding のみ」、**Embedding モデル** = `text-embedding-3-small`（または任意）。
- 既存の `KnowledgeChunk.embedding` は **768 次元**。OpenAI は `EMBEDDING_DIMENSIONS=768` のとき API に `dimensions=768` を渡して既存 DB と互換。

---

## 1. OpenAI provider の接続テスト確認

**手順**

1. 管理画面 → **LLMプロバイダ設定** 一覧: `http://localhost:8080/admin/llm_providers/llmprovidersetting/`
2. OpenAI の行を **1 件以上選択**（左のチェックボックス）。
3. アクションで「**接続テストを実行**」を選び **実行**。
4. 結果を確認:
   - 成功: 「接続テストを N 件実行しました。すべて成功しました。」＋ 一覧の **最終テスト結果** が「success」、「最終テストメッセージ」に「Chat: OK; Embedding: OK」など。
   - 失敗: メッセージに「Chat: …」や「Embedding: …」の理由が表示される。API キー・モデル名・ネットワークを確認。

**API で実行する場合**

```http
POST http://localhost:8080/api/llm-provider-settings/<id>/test-connection/
Authorization: Token <admin のトークン>
```

レスポンスの `success` と `last_test_message` で判定。

---

## 2. OpenAI EmbeddingProvider を有効化

Embedding の「既定」は **is_default=True の LLMProviderSetting** で決まります。OpenAI を Embedding に使うには、その設定をデフォルトにします。

**手順**

1. 管理画面 → **LLMプロバイダ設定** 一覧。
2. 使う **OpenAI 設定** の行で「**デフォルトとして使用**」がオンになっているか確認。
3. オフなら **編集** し、「**デフォルトとして使用**」にチェックを入れて保存。
   - 既に別の設定がデフォルトの場合、保存時にその設定の「デフォルトとして使用」は自動でオフになる（同時に 1 件のみ）。
4. **利用用途** が「Chat と Embedding」または「Embedding のみ」であること。
5. **Embedding モデル** に `text-embedding-3-small` などが入っていること（空ならコード側の既定が使われる）。

**挙動**

- `get_embedding_provider()` は、`provider_setting` が渡されていなければ **is_default=True かつ is_active=True** の設定を 1 件取得し、`usage_type` が embedding/both ならその設定で OpenAI または Ollama の Embedding provider を組み立てる。
- DB から取得した provider は **キャッシュしない** ため、管理画面でデフォルトを切り替えると、次のリクエストや `manage.py` 実行からすぐ反映される。

**Ollama に戻す場合**

- 使いたい Ollama 設定を編集し、「デフォルトとして使用」をオンにする。

---

## 3. 既存 KnowledgeChunk への embedding 再生成

OpenAI をデフォルトにした状態で、既存チャンクの embedding を一括再生成する。

**手順（Docker 例）**

```bash
docker compose exec web python manage.py rebuild_knowledge_embeddings --all
```

**成功時の出力例**

```
Embedding 再生成: updated=3, failed=0
```

- `updated`: 正常に embedding が入った件数。
- `failed`: API エラーなどで embedding が null のままの件数。0 でない場合はログ（`core.embeddings.openai_provider` や `apps.knowledge.services`）を確認。

**特定ソースだけ再生成**

```bash
docker compose exec web python manage.py rebuild_knowledge_embeddings --source_id=1
```

**確認**

- 管理画面の **ナレッジチャンク** 一覧で、該当チャンクの embedding 列が ○ になっていること。
- または DB: `SELECT id, embedding_model, embedding_updated_at FROM knowledge_knowledgechunk WHERE embedding IS NOT NULL LIMIT 5;` で `embedding_model` に OpenAI のモデル名が入っていること。

---

## 4. preview API で search_mode=vector を確認

RAG の「どの検索モードでヒットしたか」は preview API で確認できる。

**手順**

1. アプリにナレッジ（KnowledgeSource + chunk）が紐づいており、上記で **embedding 再生成済み** であること。
2. 認証付きで preview を呼ぶ:

```http
GET http://localhost:8080/api/ai-apps/<アプリslug>/knowledge-context-preview/?query=料金
Authorization: Token <トークン>
```

3. レスポンスを確認:
   - **search_mode** が `"vector"` であること。
   - **selected_chunks** に `similarity` が含まれること。
   - **rendered_context** に `[KNOWLEDGE]` と本文が含まれること。

**vector にならない場合**

- 該当アプリに紐づく chunk が無い、または embedding が null のまま → 再生成と紐づけを確認。
- クエリと本文が噛み合っていない → 別の query で試す。
- OpenAI API エラーで embedding 取得失敗 → 接続テストとログを確認。

---

## 5. Ollama embeddings と OpenAI embeddings の比較

| 項目 | Ollama (nomic-embed-text) | OpenAI (text-embedding-3-small) |
|------|---------------------------|----------------------------------|
| **設定** | LLMProviderSetting で Ollama をデフォルト、または EMBEDDING_PROVIDER=ollama | LLMProviderSetting で OpenAI をデフォルト、または EMBEDDING_PROVIDER=openai |
| **次元** | 768（EMBEDDING_DIMENSIONS 既定） | 768（API に dimensions=768 を指定して既存 DB と互換）または 1536（既定のままなら要 migration） |
| **接続** | 自前 Ollama サーバ（例: Docker ollama） | OpenAI API（API キー必要） |
| **コスト** | 無料（自前） | 従量課金 |
| **速度** | 環境依存（ローカルなら低レイテンシのことが多い） | ネットワーク往復あり |
| **切り替え** | 管理画面で「デフォルトとして使用」を切り替え → 再生成で embedding 上書き | 同上 |

**比較の進め方**

1. **OpenAI をデフォルト** にし、`rebuild_knowledge_embeddings --all` を実行。
2. preview API で同じ query を送り、`search_mode=vector` と `selected_chunks`（similarity）を記録。
3. **Ollama をデフォルト** に戻し、再度 `rebuild_knowledge_embeddings --all`。
4. 同じ query で preview を呼び、`selected_chunks` の順位・similarity を比較。
5. 必要に応じて実チャットで返答の質（ナレッジの反映度）を比較。

**注意**

- 次元が 768 のままなら、Ollama と OpenAI の embedding を「同じ DB の vector カラム」に交互に書き込める（同じ 768 次元で比較可能）。
- OpenAI を 1536 次元のまま使う場合は、`KnowledgeChunk.embedding` を 1536 に変更する migration が必要。

---

## チェックリスト（OpenAI vector search 確認完了）

- [ ] 1. OpenAI 設定で接続テストを実行し、成功（Chat: OK; Embedding: OK 等）を確認した
- [ ] 2. 該当 OpenAI 設定を「デフォルトとして使用」にし、利用用途・Embedding モデルを設定した
- [ ] 3. `rebuild_knowledge_embeddings --all` を実行し、updated > 0 かつ failed=0 を確認した
- [ ] 4. preview API で query を送り、search_mode=vector と selected_chunks（similarity）を確認した
- [ ] 5. （任意）Ollama に切り替えて再生成し、preview 結果を比較した

以上が完了すれば「OpenAI embeddings を使った vector search が動くこと」は確認済みとみなせる。
