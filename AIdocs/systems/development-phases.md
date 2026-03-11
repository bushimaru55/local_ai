# 開発フェーズと現在地

このドキュメントは、AIアプリケーションプラットフォームの開発フェーズ定義と現在地を定める。  
実装・提案・設計判断はこのフェーズ認識を前提とする。

---

## 全体目的

Django を中核とした **AI アプリケーションプラットフォーム** を構築する。  
単なるチャットアプリではなく、以下を統合できる基盤を目指す。

- 複数 AI アプリの管理
- LLM Provider 切替（Ollama / OpenAI / 将来 vLLM）
- プロンプト構造化
- ナレッジ注入
- 簡易RAG → 本格RAG
- 将来の外部チャネル連携
- 将来の運用・課金・権限管理

---

## フェーズ定義

### フェーズ1: 基盤構築
- **目的**: AIプラットフォームの土台を作る
- **内容**: Docker/Compose, Django/PostgreSQL/Redis/Worker/Nginx/Ollama, 認証, 管理画面, LLM 抽象層, Provider 切替の土台
- **完了条件**: コンテナ起動・管理画面利用可・API 利用可・LLM 疎通可

### フェーズ2: AIアプリ実行基盤
- **目的**: AIアプリを実行できる最低構造を作る
- **内容**: AppDefinition, Room/Message, ExecutionLog, provider/model 解決, user→assistant 会話実行
- **完了条件**: AIアプリ定義可能・会話実行可能・実行ログ保存可能

### フェーズ3: プロンプト構造化
- **目的**: AIアプリの人格・方針・制約を構造的に管理する
- **内容**: AppPromptProfile, identity/behavior/tool/memory/safety/default の分離, system prompt の実行時組み立て
- **完了条件**: 単一巨大 prompt ではなく、構造化 prompt を扱える

### フェーズ4: ナレッジ注入基盤
- **目的**: AIアプリに業務知識を渡せるようにする
- **内容**: KnowledgeSource, AppDefinition と KnowledgeSource の紐づけ, PromptProfile とは別レイヤで knowledge 注入
- **完了条件**: AIアプリごとに knowledge を設定し、実行時に注入できる

### フェーズ5: 簡易RAG / 検索付き注入
- **目的**: 必要なナレッジだけを選んで注入する
- **内容**: query term 抽出, KnowledgeSource の簡易スコアリング, 上位選択, preview API
- **完了条件**: 全件注入ではなく、関連 knowledge のみ注入できる

### フェーズ6: Chunk化
- **目的**: ナレッジ全文ではなく、必要な部分だけを扱う
- **内容**: KnowledgeChunk, chunk 再生成, chunk 単位検索, chunk 単位注入, preview API 拡張
- **完了条件**: 長文 knowledge でも必要部分だけ注入できる

### フェーズ7: 本格RAG
- **目的**: 意味検索に基づく知識注入へ進む
- **内容**: embedding, vector DB / pgvector 等, 類似検索, rerank, context 組み立て高度化
- **完了条件**: キーワード一致に依存しない knowledge 検索が可能

### フェーズ7.5: OpenAI Embeddings 導入確認
- **目的**: OpenAI embeddings を有効化し、vector search が動くことを確認。Ollama と比較できる状態にする
- **内容**: LLMProviderSetting の usage_type / embedding_model 拡張, OpenAIEmbeddingProvider, 管理画面での API キー登録, 接続テスト（Chat + Embedding）, デフォルト切替による embedding provider の即時反映, 既存 chunk の再生成, preview API での vector 確認, Execution.result.knowledge_search_mode の確認
- **完了条件**: OpenAI 接続テスト成功・embedding 再生成成功・preview で search_mode=vector・実チャットで knowledge_search_mode=vector が保存されること

### フェーズ7.6: 検索品質改善
- **目的**: 無関係 query の誤ヒット抑制と、vector + keyword の長所を活かした検索品質向上
- **内容**: similarity threshold（RAG_VECTOR_MIN_SIMILARITY）, hybrid search（vector と keyword の統合・ランク・上限）, search_mode / search_reason の明確化, preview API の詳細化（threshold, vector_similarity, keyword_score, final_score, matched_by）, 実チャットでの knowledge_search_reason / selected_chunk_ids 記録
- **完了条件**: hybrid search が最優先で動作し、しきい値未満で none になり得ること。preview と Execution.result で検索理由が追えること
- **詳細**: systems/phase7.6-hybrid-search.md

### フェーズ7.7: 品質確認と運用チューニング
- **目的**: RAG / hybrid search の回帰確認と境界ケース・fallback の確認。初期チューニング値の提案と runbook 記録
- **内容**: preview API 代表 query での回帰確認、実チャットでの Execution.result（knowledge_search_mode / search_reason / selected_chunk_ids）確認、chunk 0 件・knowledge 0 件・threshold 未満・空 query 等の fallback 確認、RAG 定数の維持・理由の明記、runbook 作成と AIdocs 更新
- **完了条件**: 代表 query の結果が整理されている。Execution.result の確認ができている。fallback が確認されている。チューニング値が提案または維持理由が明記されている。runbook / AIdocs に記録され、フェーズ7.7 完了判定が出せること
- **詳細**: runbooks/phase7.7-quality-tuning.md

### フェーズ8: 外部チャネル連携の基盤（Integration Layer）
- **目的**: 外部チャネル（Slack / Google Chat 等）からのイベントを既存 AI 実行基盤に安全に橋渡しする土台を整える
- **内容**: integrations app、Integration / IntegrationRoute / ExternalIdentity / IntegrationConversationBinding / IntegrationEventLog、正規化・allowlist・routing・bridge・dispatcher、POST /api/integrations/<slug>/events/、既存 send_message_and_generate_reply への接続
- **完了条件**: event endpoint が存在し、正規化・allowlist・routing・bridge が service 層で分離されている。外部イベントから Room / Message / Execution へ橋渡しでき、event log が残る。管理画面で最低限確認できる。既存機能を壊していない
- **詳細**: systems/phase8-integration-layer.md、runbooks/phase8-verification.md

### フェーズ9: 本番運用基盤
- **目的**: 実運用・商用利用に耐えるようにする
- **内容**: production settings（9.1）, APIキー暗号化（9.2 検討）, 利用量記録（Execution を一次データとして明記）, レート制限・バックアップ・監視（runbook で対応）
- **完了条件**: 本番向け設定が用意され、デプロイチェックリストと今後の対応方針が AIdocs に記載されていること
- **詳細**: systems/phase9-production-base.md、runbooks/phase9-production-checklist.md

---

## 現在地（Cursor 運用の前提）

| フェーズ | 状態 |
|----------|------|
| フェーズ1 | 完了 |
| フェーズ2 | 完了 |
| フェーズ3 | 完了 |
| フェーズ4 | 完了 |
| フェーズ5 | 完了 |
| フェーズ6 | 完了 |
| **フェーズ7** | **完了**（embedding + pgvector + 類似検索 + keyword fallback） |
| **フェーズ7.5** | **完了**（OpenAI embeddings 有効化・vector search 動作確認） |
| **フェーズ7.6** | **完了**（hybrid search・similarity threshold・search_reason） |
| **フェーズ7.7** | **完了**（品質確認・fallback 確認・RAG 定数維持・runbook 記録） |
| **フェーズ8** | **完了**（Integration Layer 基盤・webhook 受信・allowlist・routing・bridge） |
| **フェーズ9** | **着手**（9.1 production settings 完了。9.2〜9.5 は方針・runbook で記載） |

**現在地の要約**: 「フェーズ8 までで外部チャネル連携基盤まで完了。フェーズ9 で本番運用基盤の第一弾として production settings とデプロイチェックリストを追加。API キー暗号化・レート制限等は今後のサブフェーズで対応」

### フェーズ7.5 検証結果（2026-03-10）

- **接続テスト**: OpenAI 設定で Chat: OK, Embedding: OK
- **embedding 再生成**: `rebuild_knowledge_embeddings --all` で updated=1, failed=0。embedding_model=text-embedding-3-small
- **preview API**: 複数 query で search_mode=vector、selected_chunks に similarity 返却を確認
- **実チャット**: OpenAI 設定に default_model=gpt-4o-mini を設定後、送信成功。Execution.result.knowledge_search_mode=vector を確認
- **Ollama 比較**: 環境で Ollama /api/embed が 404 のため未実施。runbook に沿い、Ollama で embed 成功する環境で再試行可能
- **報告書**: runbooks/phase7.5-openai-embedding-verification-report.md

### フェーズ7.6 で追加した内容

- **similarity threshold**: RAG_VECTOR_MIN_SIMILARITY（既定 0.25）。vector 候補を filter_candidates_by_threshold で除外
- **hybrid search**: search_relevant_chunks_hybrid, merge_vector_and_keyword_candidates, rank_hybrid_candidates。chunk あり時は常に hybrid を最優先
- **search_mode / search_reason**: hybrid, vector, keyword, source, none と理由文字列を返却・記録
- **preview API**: search_reason, threshold, selected_chunks に vector_similarity, keyword_score, final_score, matched_by を追加
- **Execution.result**: knowledge_search_reason, selected_chunk_ids を追加保存
- **設定**: RAG_VECTOR_MIN_SIMILARITY, RAG_HYBRID_TOP_K, RAG_HYBRID_BONUS_BOTH, RAG_KEYWORD_MIN_SCORE
- **詳細**: systems/phase7.6-hybrid-search.md

### フェーズ7.7 で実施した内容

- **preview API 回帰**: 料金・料金プラン・サポート・返金・xyznone123・空・!!!・料・unrelatedrandomword で search_mode / search_reason / selected_chunks を確認。関連でヒット・無関係で none を確認。
- **実チャット**: ルーム2（knowledge あり）で knowledge_search_mode / knowledge_search_reason / selected_chunk_ids が Execution.result に保存されることを確認。ルーム1（knowledge なし）で none / no sources available を確認。
- **fallback**: chunk 0 件で source fallback、knowledge 0 件で none、threshold 未満で none、空 query で no vector or keyword hit を確認。
- **RAG 定数**: 全定数維持。理由は runbooks/phase7.7-quality-tuning.md に記載。
- **runbook**: phase7.7-quality-tuning.md に手順・結果・判定を記載。

### フェーズ8 で追加した内容

- **integrations app**: Integration, IntegrationRoute, ExternalIdentity, IntegrationConversationBinding, IntegrationEventLog
- **正規化**: NormalizedIntegrationEvent, normalize_generic_webhook（汎用 webhook 用）
- **allowlist**: allowlist_mode（allow_all / allowlist / deny_all）、ExternalIdentity によるブロック・許可リスト
- **routing**: channel 一致 → keyword 一致 → default route → integration default。routing_reason を記録
- **bridge**: get_or_create_room_for_event、send_message_and_generate_reply への橋渡し、IntegrationEventLog 更新
- **endpoint**: POST /api/integrations/<slug>/events/（認証なし・webhook 用）
- **詳細**: systems/phase8-integration-layer.md、runbooks/phase8-verification.md

### フェーズ9 で追加した内容（9.1）

- **config.settings.production**: 本番用設定。DEBUG=False 推奨、SECRET_KEY 本番必須化、CORS 絞り込み、SECURE_BROWSER_XSS_FILTER 等、LOGGING 設定。
- **phase9-production-base.md**: フェーズ9 のスコープとサブフェーズ（9.1〜9.5）。9.2 API キー暗号化・9.3 利用量・9.4 レート制限・9.5 バックアップ監視は方針・runbook で記載。
- **phase9-production-checklist.md**: 本番デプロイ時の環境変数・起動前チェック・セキュリティメモ・バックアップ・監視・レート制限のメモ。

### 次フェーズ候補（検討）

| 候補 | 内容 | 備考 |
|------|------|------|
| **フェーズ9.2** | API キー暗号化（DB 保存時の暗号化） | phase9-production-base.md に方針記載済み |
| **フェーズ9.3** | 利用量集計 API または管理画面 | Execution を一次データとして活用 |
| **Slack 本実装** | 署名検証・Slack payload 正規化・返信送信 | phase8 基盤の上に adapter 追加 |
| **reranker** | 候補を rerank モデルで並べ替え | フェーズ7.6 では未実装 |
| **監視・アラート** | 失敗率・ヘルスチェックのアラート | 本番運用前に検討 |
| **フロント＋アダプタ（GUI 連携）** | 3層（Backend｜Adapter｜Frontend）でユーザー向け GUI とシームレス連携 | systems/frontend-adapter-design.md に設計・仕様を記載済み |

---

## フェーズ7 最小実装で追加した内容

- **PostgreSQL + pgvector**: VectorExtension、KnowledgeChunk.embedding (768次元, null=True)
- **embedding 生成**: core/embedding（Ollama /api/embed）、OLLAMA_EMBED_MODEL / EMBEDDING_DIMENSIONS
- **chunk 保存時**: rebuild_chunks_for_knowledge_source 内で get_embedding して保存（失敗時は null のまま）
- **類似検索**: search_similar_chunks（CosineDistance）、select_relevant_chunks_by_vector（失敗時 None → キーワードフォールバック）
- **chat**: render_knowledge_context が vector 優先 → 使えなければ既存キーワード検索
- **preview API**: search_type / search_mode (vector / keyword / source)、selected_chunks に similarity または score
- **embedding 抽象層**: core/embeddings（BaseEmbeddingProvider, factory, Ollama）。core/embedding は委譲で互換維持
- **メタ情報**: KnowledgeChunk.embedding_model, embedding_updated_at（migration 0004）
- **再生成**: rebuild_embedding_for_chunk, rebuild_embeddings_for_source, rebuild_embeddings_for_all_chunks。管理コマンド rebuild_knowledge_embeddings（--all / --source_id）。管理画面アクション
- **設定**: RAG_VECTOR_TOP_K, RAG_MAX_CONTEXT_CHARS, EMBEDDING_PROVIDER, RAG_KEYWORD_FALLBACK_ENABLED
- **詳細**: systems/phase7-rag-implementation.md を参照
- **動作確認**: runbooks/phase7-verification.md（pgvector 確認・embedding 一括・preview/chat ケース別・RAG 定数・Execution の search_mode 記録）

### フェーズ7 スコープ（今回の対象外）

- reranker
- ハイブリッド検索の最適化
- 複数 embedding provider の完全対応
- OpenAI キー本格運用
- 利用量課金
- 本番セキュリティ強化

### フェーズ7 成功条件（満たしていること）

| 条件 | 対応 |
|------|------|
| KnowledgeChunk に embedding を保持できる | KnowledgeChunk.embedding (VectorField)、rebuild 時 get_embedding で保存 |
| クエリ embedding を生成できる | get_embedding(query_text)、get_query_text_from_room(room) |
| 類似 chunk を上位取得できる | search_similar_chunks、select_relevant_chunks_by_vector、CosineDistance で top_n |
| chat 実行時に vector search 結果を knowledge context として注入できる | render_knowledge_context が vector 優先で render_knowledge_context_from_chunks に渡す |
| preview API で結果確認できる | knowledge-context-preview で selected_chunks + similarity / score + rendered_context |
| 既存の簡易検索へ fallback できる | select_relevant_chunks_by_vector が None/空のとき select_relevant_knowledge_chunks を使用 |

---

## フェーズ6 で実装済みの内容

- **KnowledgeChunk モデル**: knowledge_source (FK), chunk_index, content, char_count, is_active（migration 0002）
- **chunk 生成**: split_text_into_chunks（段落優先・max_chars/overlap）, rebuild_chunks_for_knowledge_source, 保存時 signal で自動再生成
- **chunk 単位検索**: score_knowledge_chunk, select_relevant_knowledge_chunks, get_active_chunks_for_sources（apps.knowledge.services）
- **chunk 単位注入**: render_knowledge_context（chat）が chunk あり時は chunk 選択・render_knowledge_context_from_chunks、未生成時は source 単位フォールバック
- **preview API**: GET knowledge-context-preview が selected_chunks / rendered_context を返す（chunk あり時）
- **既存レイヤ**: PromptProfile / KnowledgeSource / AppDefinition / ProviderSetting / chat 実行フローは変更せず拡張のみ

---

## 設計・実装の拘束事項

1. **フェーズを飛ばさない**  
   いきなり課金・本番機能に飛ばない。次はフェーズ7（本格RAG）の検討を前提にする。

2. **現在地に合った提案**  
   chunk 化は完了。次に embedding / vector search → その後に OpenAI 本格併用・運用強化。

3. **既存レイヤを壊さない**  
   - PromptProfile = 人格・方針  
   - Knowledge = 事実データ  
   - ProviderSetting = LLM 接続設定  
   - chat/services = 実行時組み立て  
   - ai_apps = AIアプリ定義  

4. **単一巨大 prompt に戻さない**  
   PromptProfile と Knowledge を混ぜない。役割ごとに分離したまま拡張する。

5. **将来差し替えやすい形を優先**  
   簡易検索 → chunk 検索 → embedding → vector DB の進化を想定し、関数・service を分離する。

---

## Cursor への指示（提案時の明示）

新しい機能を提案するときは以下を明示する。

- **どのフェーズに属するか**
- **今やるべきか後回しか**
- **既存構成にどう差し込むか**

---

## 変更履歴

| 日付 | 変更点 | 理由 |
|------|--------|------|
| 2025-03-09 | 新規作成 | 開発フェーズと現在地を AIdocs に記録し、仕様駆動の前提とする |
| 2025-03-09 | フェーズ5→完了、フェーズ6→完了に更新。フェーズ6実装済み内容を追記 | 次の開発フェーズ進捗に合わせて現在地を更新 |
| 2025-03-09 | フェーズ7 最小実装完了。pgvector/embedding/類似検索/chat・preview 拡張を追記 | 本格RAG 最小実装の反映 |
| 2025-03-09 | フェーズ7 拡張: embedding 抽象層(core/embeddings)、embedding_model/embedding_updated_at、再生成API・管理コマンド・管理画面、search_mode、phase7-rag-implementation.md 新規 | 仕様書と実装の整合・運用しやすさのため |
| 2026-03-10 | フェーズ7 完了、フェーズ7.5 追加・完了。OpenAI embeddings 有効化・検証結果・次フェーズ候補を追記 | フェーズ7.5 完了判定と現在地の整理 |
| 2026-03-10 | フェーズ7.6 追加・完了。hybrid search・similarity threshold・search_reason・preview 拡張・phase7.6-hybrid-search.md 新規 | 検索品質改善の反映 |
| 2026-03-10 | フェーズ7.7 追加・完了。品質確認・fallback 確認・RAG 定数維持・runbooks/phase7.7-quality-tuning.md 新規 | 運用チューニングと runbook 記録 |
| 2026-03-10 | フェーズ8 基盤実装。integrations app・event endpoint・allowlist・routing・bridge・phase8-integration-layer.md / phase8-verification.md 追加 | 外部チャネル連携の土台 |
| 2026-03-10 | フェーズ9 着手。production settings（9.1）・phase9-production-base.md・phase9-production-checklist.md 追加 | 本番運用基盤の第一弾 |
