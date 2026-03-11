# フェーズ7.6: 検索品質改善（hybrid search と similarity threshold）

## 目的

- vector search は動いているが、無関係 query でも chunk が返る・表層一致に弱い・検索品質が粗いという課題を軽減する。
- **hybrid search**（vector + keyword の統合）と **similarity しきい値** を導入し、関連性の低い知識の混入を抑え、preview / 実チャットで検索の理由が追いやすい状態にする。

## スコープ（今回やったこと）

- similarity threshold（RAG_VECTOR_MIN_SIMILARITY）
- hybrid search（vector 候補 + keyword 候補の統合・ランク・上限）
- score 統合ルール（both 時は加点）
- preview API の詳細化（search_reason, threshold, vector_similarity, keyword_score, final_score, matched_by）
- chat での search_mode / search_reason / selected_chunk_ids の反映
- 設定値の追加（RAG_VECTOR_MIN_SIMILARITY, RAG_HYBRID_TOP_K, RAG_HYBRID_BONUS_BOTH, RAG_KEYWORD_MIN_SCORE）
- ログ（threshold 適用・hybrid 経路）の追加

## スコープ外（今回やらないこと）

- reranker モデル導入
- BM25 本格実装
- 学習ベースの relevance tuning
- query rewriting の高度化
- 複数 vector provider 同時比較基盤

---

## 検索戦略の整理

### 検索段階（内部）

1. **vector candidate 取得**: select_relevant_chunks_by_vector → search_similar_chunks（pgvector CosineDistance）
2. **vector threshold 適用**: filter_candidates_by_threshold（RAG_VECTOR_MIN_SIMILARITY 未満を除外）
3. **keyword candidate 取得**: select_relevant_knowledge_chunks（既存 score_knowledge_chunk、RAG_KEYWORD_MIN_SCORE 以上）
4. **統合**: merge_vector_and_keyword_candidates（chunk id でマージ、both 時は RAG_HYBRID_BONUS_BOTH 加点）
5. **ランク・上限**: rank_hybrid_candidates（final_score 降順、RAG_HYBRID_TOP_K 件）
6. **search_mode / search_reason 決定**: 採用候補の matched_by 構成に応じて hybrid / vector / keyword と理由を設定

### search_mode の値

| 値 | 意味 |
|----|------|
| hybrid | vector と keyword の両方の候補が統合されて採用された |
| vector | vector 候補のみがしきい値を超えて採用された |
| keyword | keyword 候補のみが採用された |
| source | chunk が無く、source 単位でフォールバックした |
| none | 候補が無い、またはしきい値・統合後に 1 件も残らなかった |

### search_reason の例

- `hybrid merged result`
- `vector candidates passed threshold`
- `keyword only hit`
- `no candidate passed threshold`
- `no vector or keyword hit`
- `no chunks available`
- `no sources available`
- `source fallback (no chunks)`
- `no source hit`

---

## Similarity threshold

- **設定**: RAG_VECTOR_MIN_SIMILARITY（既定 0.25）
- **適用**: vector 候補の similarity がこの値未満のものは採用しない（filter_candidates_by_threshold）
- **効果**: 無関係 query で「常に 1 件返る」問題を軽減。chunk が 1 件だけでも similarity が低ければ none になり得る。

---

## Hybrid search のルール

1. **vector 候補**: select_relevant_chunks_by_vector で取得 → threshold 未満を除外。
2. **keyword 候補**: select_relevant_knowledge_chunks で RAG_KEYWORD_MIN_SCORE 以上を取得。
3. **マージ**: chunk id で統合。両方に存在する場合は matched_by="both"、final_score = vector_similarity + (keyword_score / max_keyword) + RAG_HYBRID_BONUS_BOTH。
4. **vector のみ**: final_score = vector_similarity、matched_by="vector"。
5. **keyword のみ**: final_score = keyword_score / max_keyword（0〜1 スケール）、matched_by="keyword"。
6. **ランク**: final_score 降順でソートし、上位 RAG_HYBRID_TOP_K 件を採用。

---

## Fallback 方針

- **chunk あり**: hybrid search のみ使用。ヒットしなければ search_mode=none（従来の「vector 失敗 → keyword」の単純フォールバックは廃止せず、hybrid 内で両方取得して統合）。
- **chunk なし**: source 単位の検索にフォールバック（従来どおり）。
- **embedding 未整備**: vector 候補は 0 件。keyword 候補のみで hybrid 結果が得られる（keyword only hit）。
- **vector API 失敗**: select_relevant_chunks_by_vector が None を返すため vector 候補 0 件。keyword のみで採用可能。

---

## Preview API 拡張

**GET** `/api/ai-apps/<slug>/knowledge-context-preview/?query=...`

**レスポンス例（chunk あり・hybrid ヒット時）**

```json
{
  "query": "料金プランを教えて",
  "search_mode": "hybrid",
  "search_reason": "hybrid merged result",
  "threshold": 0.25,
  "selected_chunks": [
    {
      "id": 3,
      "knowledge_source_id": 1,
      "knowledge_source_title": "検証用ナレッジ",
      "chunk_index": 0,
      "vector_similarity": 0.5643,
      "keyword_score": 5,
      "final_score": 0.7643,
      "matched_by": "both"
    }
  ],
  "rendered_context": "[KNOWLEDGE]\n- ソース: ..."
}
```

**chunk なし・source フォールバック時**: search_mode="source", search_reason="source fallback (no chunks)", selected_chunks=[], selected_knowledge_sources=[...]

**ヒット 0 時**: search_mode="none", search_reason="no candidate passed threshold" 等、selected_chunks=[], rendered_context=""

---

## 実行結果（Execution.result）への記録

chat 実行成功時、`build_llm_messages` の meta が result にマージされ、以下が保存される。

| キー | 説明 |
|------|------|
| knowledge_search_mode | hybrid / vector / keyword / source / none |
| knowledge_search_reason | 上記 search_reason の例のいずれか |
| selected_chunk_ids | 採用した KnowledgeChunk の id のリスト（source の場合は空） |

---

## 設定値一覧

| 設定 | 既定値 | 説明 |
|------|--------|------|
| RAG_VECTOR_TOP_K | 10 | vector 検索で取得する候補数上限 |
| RAG_VECTOR_MIN_SIMILARITY | 0.25 | これ未満の vector 候補は採用しない |
| RAG_HYBRID_TOP_K | 5 | 統合後の採用 chunk 数上限 |
| RAG_HYBRID_BONUS_BOTH | 0.2 | vector と keyword 両方ヒット時の加点 |
| RAG_KEYWORD_MIN_SCORE | 1 | keyword 候補の最低スコア |
| RAG_MAX_CONTEXT_CHARS | 12000 | knowledge context の最大文字数 |

---

## 今後の改善余地

- RAG_VECTOR_MIN_SIMILARITY のチューニング（0.2〜0.3 の範囲で検証）
- RAG_HYBRID_TOP_K と RAG_VECTOR_TOP_K のバランス
- keyword スコアの正規化方法の見直し（現状は最大値で割る 0〜1）
- reranker の導入（候補をさらに絞る）
- BM25 等の keyword 側強化

---

## 実装サマリ（実装後に示す項目）

### 1. 追加・変更した関数

**apps/knowledge/services.py**

- `_rag_vector_top_k()`, `_rag_vector_min_similarity()`, `_rag_hybrid_top_k()`, `_rag_hybrid_bonus_both()`, `_rag_keyword_min_score()` — 設定読出し
- `filter_candidates_by_threshold(vector_candidates, min_similarity)` — vector 候補のしきい値フィルタ
- `merge_vector_and_keyword_candidates(vector_candidates, keyword_candidates, bonus)` — chunk id でマージ・final_score / matched_by 付与
- `rank_hybrid_candidates(candidates, top_k)` — final_score 降順・上位 top_k
- `search_relevant_chunks_hybrid(sources, query_text, query_terms, chunks=None)` — 上記を組み合わせて (ranked_candidates, search_mode, search_reason) を返す

**apps/chat/services.py**

- `render_knowledge_context(room)` — 戻り値を `(context, search_mode, search_reason, selected_chunk_ids)` の 4 要素に変更。chunk あり時は hybrid のみ使用。
- `build_llm_messages(room)` — render_knowledge_context の 4 要素を受け、meta に `knowledge_search_mode`, `knowledge_search_reason`, `selected_chunk_ids` を設定。

**apps/ai_apps/api_views.py**

- `knowledge_context_preview` — chunk あり時は `search_relevant_chunks_hybrid` を呼び、レスポンスに `search_reason`, `threshold`, `selected_chunks` 内の `vector_similarity`, `keyword_score`, `final_score`, `matched_by` を追加。

### 2. migration の有無

**なし**（モデル変更なし）

### 3. hybrid search のルール

本ドキュメント「Hybrid search のルール」節のとおり。vector 候補に threshold 適用 → keyword 候補と chunk id でマージ → both 時は加点 → final_score 降順で上位 RAG_HYBRID_TOP_K 件。search_mode / search_reason は採用結果から決定。

### 4. similarity threshold の初期値

**RAG_VECTOR_MIN_SIMILARITY = 0.25**（config/settings/base.py、環境変数 `RAG_VECTOR_MIN_SIMILARITY` で上書き可）

### 5. preview API のレスポンス例

- **無関係 query（xyznone123）**: `search_mode="none"`, `search_reason="no candidate passed threshold"`, `selected_chunks=[]`, `threshold=0.25`
- **関連 query（料金）**: `search_mode="keyword"`, `search_reason="keyword only hit"`, selected_chunks に 1 件（keyword_score, final_score, matched_by="keyword"）
- **関連 query（料金プランを教えて）**: `search_mode="vector"`, `search_reason="vector candidates passed threshold"`, selected_chunks に 1 件（vector_similarity≈0.56, matched_by="vector"）

### 6. chat 実行時 result に残る項目

Execution.result にマージされる meta より: `knowledge_search_mode`, `knowledge_search_reason`, `selected_chunk_ids`（リスト）

### 7. 無関係 query でどう改善されたか

- **改善前**: vector のみで類似度が低くても「1 件返す」実装だと無関係 query でも chunk が返り得た。
- **改善後**: vector に similarity threshold（0.25）を適用するため、類似度が低い無関係 query（例: xyznone123）では候補が 0 件となり、search_mode=none, search_reason="no candidate passed threshold" で chunk が返らない。

### 8. 変更ファイル一覧

- backend/config/settings/base.py
- backend/apps/knowledge/services.py
- backend/apps/chat/services.py
- backend/apps/ai_apps/api_views.py
- AIdocs/systems/phase7.6-hybrid-search.md（新規）
- AIdocs/systems/development-phases.md
- AIdocs/systems/phase7-rag-implementation.md
- AIdocs/INDEX.md

### 9. AIdocs の更新内容

- **development-phases.md**: フェーズ7.6 の定義・完了条件・「フェーズ7.6 で追加した内容」・現在地テーブル・次フェーズ候補を追加・更新。変更履歴に 7.6 完了を追記。
- **phase7-rag-implementation.md**: Fallback 方針に「フェーズ7.6 以降は hybrid 最優先」を追記。変更履歴に 7.6 拡張を追記。
- **phase7.6-hybrid-search.md**: 新規。目的・スコープ・検索戦略・threshold・hybrid ルール・fallback・preview・Execution 記録・設定・改善余地・本実装サマリを記載。
- **INDEX.md**: systems 一覧に phase7.6-hybrid-search.md を追加。

### 10. 次にやるべき作業（3〜5 個）

1. **INDEX.md の参照順**: 必要に応じて phase7.6 を推奨参照順に追加（済の場合は不要）
2. **動作確認の記録**: query「料金」「料金プランを教えて」「サポートの回答時間」「返金できますか」「xyznone123」で preview を実行し、search_mode / selected_chunks / search_reason を記録・検証
3. **回帰確認**: query 空文字・chunk 0 件・embedding 失敗時も source / none にフォールバックすることを確認
4. **Execution 確認**: 実チャット実行後、Execution の result に knowledge_search_mode / knowledge_search_reason / selected_chunk_ids が保存されていることを API または管理画面で確認
5. **RAG チューニング**: 運用データを元に RAG_VECTOR_MIN_SIMILARITY や RAG_HYBRID_TOP_K の調整を検討
