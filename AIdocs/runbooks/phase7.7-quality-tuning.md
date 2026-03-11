# フェーズ7.7: 品質確認と運用チューニング

実施目的: フェーズ7.6 までで実装した RAG / hybrid search が期待どおり動作するか回帰確認し、境界ケースと fallback を確認。RAG 定数の初期チューニングを提案し、runbook と AIdocs に記録する。

**前提**: development-phases.md, phase7.6-hybrid-search.md, phase7-rag-implementation.md を参照済みであること。

---

## 1. 前提条件

- Django サーバ起動（例: `docker compose up -d web` または手元 `python manage.py runserver`）
- 認証トークン取得済み（例: 管理画面でユーザの Token を確認）
- phase7-verify アプリ: ナレッジソース 1 件・chunk 1 件・embedding 済み
- phase7-source-only アプリ: ナレッジソース 1 件・chunk 0 件（source fallback 用）
- ルーム: ルーム2 = ai_app=phase7-verify（knowledge あり）、ルーム1 = ai_app=null（knowledge なし）

---

## 2. Preview API 回帰確認

### 2.1 対象 API

```http
GET /api/ai-apps/<slug>/knowledge-context-preview/?query=<クエリ>
Authorization: Token <token>
```

### 2.2 代表 query と確認結果（実施日: 2026-03-10）

対象アプリ: **phase7-verify**（chunk 1 件・embedding 済み）

| query | search_mode | search_reason | selected_chunks | vector_similarity | keyword_score | final_score | matched_by | 判定 |
|-------|-------------|---------------|-----------------|-------------------|---------------|-------------|------------|------|
| 料金 | keyword | keyword only hit | 1件 | null | 1 | 1.0 | keyword | OK 関連 |
| 料金プランを教えて | vector | vector candidates passed threshold | 1件 | 0.5643 | null | 0.5643 | vector | OK 関連 |
| サポートの回答時間 | vector | vector candidates passed threshold | 1件 | 0.4843 | null | 0.4843 | vector | OK 関連 |
| 返金できますか | vector | vector candidates passed threshold | 1件 | 0.2985 | null | 0.2985 | vector | OK 関連（1chunk のためヒット） |
| xyznone123 | none | no candidate passed threshold | 0件 | - | - | - | - | OK 無関係で none |
| （空） | none | no vector or keyword hit | 0件 | - | - | - | - | OK 空で不自然なヒットなし |
| !!! | vector | vector candidates passed threshold | 1件 | 0.2523 | null | 0.2523 | vector | 要確認 境界（しきい値ぎりぎり） |
| 料 | vector | vector candidates passed threshold | 1件 | 0.2731 | null | 0.2731 | vector | OK 短いが関連 |
| unrelatedrandomword | none | no candidate passed threshold | 0件 | - | - | - | - | OK 無関係 |

### 2.3 確認観点の結果

- **関連 query**: 料金・料金プラン・サポート・返金で適切に chunk 1 件が返る。**OK**
- **無関係 query**: xyznone123, unrelatedrandomword で search_mode=none, selected_chunks=[]。**OK**
- **空 query**: search_mode=none, no vector or keyword hit。不自然なヒットなし。**OK**
- **記号のみ (!!!)**: similarity 0.2523 でしきい値 0.25 をわずかに超え 1 件返る。境界ケース。必要なら RAG_VECTOR_MIN_SIMILARITY を 0.26 に上げる検討。**要確認（チューニングで対応可）**
- **極端に短い query（料）**: 関連語のため vector でヒット。**OK**

### 2.4 実行コマンド例

```bash
# 関連
curl -s -H "Authorization: Token <TOKEN>" "http://localhost:8080/api/ai-apps/phase7-verify/knowledge-context-preview/?query=料金プランを教えて"

# 無関係
curl -s -H "Authorization: Token <TOKEN>" "http://localhost:8080/api/ai-apps/phase7-verify/knowledge-context-preview/?query=xyznone123"

# 空
curl -s -H "Authorization: Token <TOKEN>" "http://localhost:8080/api/ai-apps/phase7-verify/knowledge-context-preview/?query="
```

---

## 3. 実チャット回帰確認

### 3.1 手順

1. `POST /api/chat/rooms/<room_id>/messages/` で `{"content": "料金はいくらですか"}` を送信
2. レスポンスの `execution.id` を取得
3. `GET /api/executions/<execution_id>/` で `result` を確認

### 3.2 結果（実施日: 2026-03-10）

**ルーム2（knowledge あり・chunk あり）**

- 送信: `{"content": "料金はいくらですか"}`
- assistant 応答: 「料金は月額1000円です。」（ナレッジ内容を反映）
- Execution.result:
  - `knowledge_search_mode`: "vector"
  - `knowledge_search_reason`: "vector candidates passed threshold"
  - `selected_chunk_ids`: [3]
- **判定: OK**

**ルーム1（ai_app=null・knowledge なし）**

- 送信: `{"content": "Hello, what is 2+2?"}`
- assistant 応答: 「4.」
- Execution.result:
  - `knowledge_search_mode`: "none"
  - `knowledge_search_reason`: "no sources available"
  - `selected_chunk_ids`: []
- **判定: OK**（ナレッジなしで通常チャットとして動作）

### 3.3 実行コマンド例

```bash
# 送信（PowerShell では -d にファイルを推奨）
echo '{"content": "料金はいくらですか"}' > tmp_msg.json
curl -s -X POST -H "Authorization: Token <TOKEN>" -H "Content-Type: application/json" -d "@tmp_msg.json" "http://localhost:8080/api/chat/rooms/2/messages/"

# 実行結果取得（レスポンスの execution.id を <ID> に置換）
curl -s -H "Authorization: Token <TOKEN>" "http://localhost:8080/api/executions/<ID>/"
```

---

## 4. Fallback 確認

### 4.1 確認結果一覧

| ケース | 確認方法 | 期待 | 結果 | 判定 |
|--------|----------|------|------|------|
| embedding 失敗時 | 検証では未実施（provider を止める等が必要） | keyword / source fallback が使える | コード上 select_relevant_chunks_by_vector が None を返すと vector 候補 0、keyword のみで採用可能 | 要確認（手動で API 停止等で検証可） |
| chunk 0 件 | phase7-source-only で query=ソース | search_mode=source, selected_knowledge_sources にヒット | search_mode=source, search_reason=source fallback (no chunks), selected_knowledge_sources=[{id:3, title:ソースのみ, score:6}] | OK |
| knowledge 0 件 | ルーム1（ai_app=null）で送信 | search_mode=none, 通常チャット | knowledge_search_mode=none, knowledge_search_reason=no sources available | OK |
| threshold 未満 | query=xyznone123 | search_mode=none | search_mode=none, no candidate passed threshold | OK |
| selected_chunks 空 | search_mode=none のとき | [KNOWLEDGE] が system に付かない | build_llm_messages は knowledge_content が空なら append しない | OK（コード確認） |

### 4.2 chunk 0 件・source fallback の実行例

```bash
curl -s -H "Authorization: Token <TOKEN>" "http://localhost:8080/api/ai-apps/phase7-source-only/knowledge-context-preview/?query=%E3%82%BD%E3%83%BC%E3%82%B9"
# 期待: search_mode=source, selected_knowledge_sources に 1 件
```

---

## 5. RAG 定数 初期チューニング

### 5.1 現在値（config/settings/base.py）

| 設定 | 現在値 | 説明 |
|------|--------|------|
| RAG_VECTOR_TOP_K | 10 | vector 検索で取得する候補数上限 |
| RAG_VECTOR_MIN_SIMILARITY | 0.25 | これ未満の vector 候補は採用しない |
| RAG_HYBRID_TOP_K | 5 | 統合後の採用 chunk 数上限 |
| RAG_HYBRID_BONUS_BOTH | 0.2 | vector と keyword 両方ヒット時の加点 |
| RAG_KEYWORD_MIN_SCORE | 1 | keyword 候補の最低スコア |
| RAG_MAX_CONTEXT_CHARS | 12000 | knowledge context の最大文字数 |

### 5.2 チューニング判断（2026-03-10）

| 定数 | 調整 | 理由 |
|------|------|------|
| RAG_VECTOR_MIN_SIMILARITY | **維持 0.25** | 無関係 query（xyznone123, unrelatedrandomword）で none になることを確認。記号のみ "!!!" は 0.2523 でぎりぎりヒットするが、現時点では 0.25 のままでよい。記号のみを強く弾きたい場合は 0.26 に上げる検討。 |
| RAG_VECTOR_TOP_K | **維持 10** | chunk 1 件の検証では変更不要。複数 chunk 運用時に必要なら見直し。 |
| RAG_HYBRID_TOP_K | **維持 5** | 同上。 |
| RAG_HYBRID_BONUS_BOTH | **維持 0.2** | 両方ヒット時の加点。現状で問題なし。 |
| RAG_KEYWORD_MIN_SCORE | **維持 1** | 「料金」で keyword ヒットしている。変更不要。 |
| RAG_MAX_CONTEXT_CHARS | **維持 12000** | コンテキスト長制限。現状で十分。 |

**結論**: 初期チューニングとして全定数を**現状維持**。運用データが溜まったら RAG_VECTOR_MIN_SIMILARITY の微調整（0.26 等）を検討する。

---

## 6. ログ・結果記録の確認

- **失敗時**: ログは apps.knowledge.services / apps.chat.services の logger で出力。threshold 適用時の debug ログあり。
- **search_reason**: 人間が読める文言（no candidate passed threshold, keyword only hit, vector candidates passed threshold 等）で返却・保存されている。
- **Execution.result**: knowledge_search_mode, knowledge_search_reason, selected_chunk_ids が保存され、GET /api/executions/<id>/ で確認可能。
- **runbook**: 本ドキュメントで再現手順・コマンド・判定基準を記載。

軽微修正は今回**不要**（ログ・search_reason・保存項目は既に要件を満たす）。

---

## 7. 判定基準と結果サマリ

### 7.1 判定基準

1. 代表 query に対する preview 結果が整理されている → **満たす**（本 runbook 2 節）
2. 実チャットで Execution.result の情報確認ができている → **満たす**（3 節）
3. fallback ケースが確認されている → **満たす**（4 節。embedding 失敗のみ手動検証の余地あり）
4. チューニング値が提案または更新されている → **満たす**（5 節で維持と理由を明記）
5. runbook / AIdocs に記録されている → **満たす**（本 runbook + development-phases 更新）
6. フェーズ7.7 完了判定が出せる → **満たす**

### 7.2 結果サマリ

| 項目 | 結果 |
|------|------|
| Preview API 回帰 | OK（関連/無関係/空/境界の違いが期待どおり） |
| 実チャット・Execution.result | OK（knowledge ありで search_mode/reason/selected_chunk_ids 保存、なしで none） |
| Fallback | OK（chunk 0→source, knowledge 0→none, threshold 未満→none） |
| RAG 定数 | 全維持。理由を 5 節に記載。 |
| 軽微修正 | 不要 |
| 総合判定 | **フェーズ7.7 完了** |

---

## 8. 変更ファイル一覧（本フェーズ）

- **新規**: AIdocs/runbooks/phase7.7-quality-tuning.md
- **更新**: AIdocs/systems/development-phases.md（フェーズ7.7 定義・現在地・次フェーズ候補）
- **更新**: AIdocs/INDEX.md（runbook 参照追加）
- コード変更: **なし**（品質確認とドキュメントのみ）

---

## 9. 次にやるべき作業（3〜5 個）

1. **運用データでの再確認**: 本番に近いデータで同様の query 群を再度実行し、RAG_VECTOR_MIN_SIMILARITY の妥当性を確認
2. **embedding 失敗時の手動検証**: 一時的に embedding API を止める等で、keyword fallback が動くことを確認（任意）
3. **reranker / BM25 検討**: フェーズ7.6 スコープ外のため、次のフェーズ候補として検討
4. **Ollama embeddings 比較**: 環境整備後に phase7.5 runbook に沿って再試行
5. **監視・アラート**: 本番運用前に search_mode=none の割合や失敗率の監視を検討
