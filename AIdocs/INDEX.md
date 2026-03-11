# AIdocs INDEX（入口）

このフォルダは「プロジェクトの仕様・運用・手順」の唯一の基準（Single Source of Truth）です。

## 推奨の参照順
0. **admin-usage-guide.md** : 管理画面の使い方（左メニュー順の解説）
1. environments/ : 環境ごとの差分・接続方法・制約
2. systems/      : システム構成・依存関係・設計方針
   - **systems/development-phases.md** : 開発フェーズ定義・現在地（実装・提案の前提）
   - **systems/knowledge-chunk-design.md** : ナレッジ Chunk 設計（フェーズ6・検索・注入フロー）
   - **systems/phase7-rag-implementation.md** : フェーズ7 本格RAG 最小実装（pgvector・embedding・再生成・fallback）
   - **systems/phase7.6-hybrid-search.md** : フェーズ7.6 検索品質改善（hybrid search・similarity threshold・search_reason）
   - **systems/phase8-integration-layer.md** : フェーズ8 外部チャネル連携基盤（Integration Layer・routing・allowlist・bridge）
   - **systems/phase9-production-base.md** : フェーズ9 本番運用基盤（production settings・スコープ 9.1〜9.5）
   - **systems/frontend-adapter-design.md** : フロント・アダプタ・バックエンド 3層設計と GUI 連携仕様
3. runbooks/     : 手順書（デプロイ/復旧/検証/定常作業）
   - **runbooks/phase7-verification.md** : フェーズ7 RAG 動作確認・安定化（pgvector/embedding/preview/chat）
   - **runbooks/phase7-verification-report.md** : フェーズ7 動作確認結果（チェック項目別・総合判定）
   - **runbooks/phase7.7-quality-tuning.md** : フェーズ7.7 品質確認と運用チューニング（preview/chat 回帰・fallback・RAG 定数・判定）
   - **runbooks/phase8-verification.md** : フェーズ8 外部チャネル連携基盤の検証手順
   - **runbooks/phase9-production-checklist.md** : フェーズ9 本番デプロイチェックリスト・バックアップ・監視メモ
4. faq/          : よくある質問・小さなTips

## 追記ルール（必須）
- 秘密情報は書かない（参照方法のみ記載）
- 変更は「日付 + 変更点 + 理由 + 影響範囲」を添える
- 仕様が未確定なら、未確定であることと判断材料を明記する
