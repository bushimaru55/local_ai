# フェーズ9: 本番運用基盤

## 目的

実運用・商用利用に耐える安全性・保守性を整える。既存フェーズを壊さず、本番向け設定・セキュリティの土台を用意する。

## 背景

- フェーズ1〜8 で AI アプリ実行・RAG・外部チャネル基盤まで完了している。
- 本番では DEBUG 無効化、SECRET_KEY/ALLOWED_HOSTS の適切な設定、CORS の絞り込み、API キー保護、利用状況の把握が求められる。
- フェーズ9 は一度にすべてを完了させるのではなく、**サブフェーズで段階的に**進める。

---

## スコープ（サブフェーズ）

### 9.1 Production settings（今回実施）

- **config.settings.production** を新設し、本番用の設定を集約する。
- 内容: DEBUG=False（または env）、SECRET_KEY / ALLOWED_HOSTS を本番で必須化、CORS の絞り込み（CORS_ALLOW_ALL_ORIGINS=False、CORS_ALLOWED_ORIGINS から読み取り）、本番用セキュリティミドルウェアの推奨（SECURE_BROWSER_XSS_FILTER 等）、ログレベル。
- 開発時は従来どおり `config.settings.local`。本番では環境変数 `DJANGO_SETTINGS_MODULE=config.settings.production` で起動。

### 9.2 API キー暗号化（今後の検討）

- **現状**: LLMProviderSetting.api_key は平文で DB に保存。管理画面ではマスク表示・空保存で維持。
- **将来**: 保存時に暗号化（Fernet 等）、読み出し時に復号。設定キーは環境変数で注入。既存レコードの移行手順を runbook に記載。
- 今回のフェーズ9.1 では**実装せず**、方針のみ本ドキュメントに記載。

### 9.3 利用量記録

- **現状**: Execution が各回の実行（prompt, model_used, status, result）を記録。provider_setting と紐づく。
- **活用**: 集計用に Execution を provider / user / 日別で集計すれば利用量把握可能。必要に応じて LLMUsageSummary 等の集計モデルを追加。
- 今回のフェーズ9.1 では**既存 Execution を「利用量の一次データ」として明記**し、必要なら集計 API や管理画面は後続で追加。

### 9.4 レート制限

- **方針**: チャット API や integration events にレート制限をかけたい場合は、django-ratelimit や Nginx 側の limit_req で対応可能。
- 今回のフェーズ9.1 では**実装せず**、runbook に「本番では Nginx または middleware でレート制限を検討」と記載。

### 9.5 バックアップ・監視

- **バックアップ**: DB（PostgreSQL）のバックアップ手順を runbook に記載。Django コード側の変更は行わない。
- **監視**: ヘルスチェック endpoint（/api/health/）は既存。ログ出力・アラート設定は運用で実施。
- 今回のフェーズ9.1 では**runbook に本番デプロイチェックリストとバックアップ・監視のメモ**を追加する。

---

## 今回の完了条件（9.1）

- `config.settings.production` が存在し、本番向けのデフォルトが設定されている。
- 環境変数で `DJANGO_SETTINGS_MODULE=config.settings.production` を指定して起動できる。
- AIdocs にフェーズ9 のスコープと 9.2〜9.5 の今後の対応を記載している。
- 既存の開発用設定（local）とチャット・RAG・Integration の動作を壊していない。

---

## 本番用環境変数の例

| 変数 | 説明 | 必須（本番） |
|------|------|--------------|
| DJANGO_SETTINGS_MODULE | config.settings.production | 推奨 |
| SECRET_KEY | 強力な乱数文字列 | 必須 |
| ALLOWED_HOSTS | カンマ区切りホスト名 | 必須 |
| DEBUG | False | 推奨 |
| CORS_ALLOW_ALL_ORIGINS | False | 推奨 |
| CORS_ALLOWED_ORIGINS | 許可するオリジン（カンマ区切り） | CORS 絞り込み時 |
| POSTGRES_* / DATABASE_* | DB 接続 | 必須 |
| CELERY_BROKER_URL | Redis URL 等 | 必要に応じ |

---

## 参照

- development-phases.md（フェーズ9 定義）
- runbooks/phase9-production-checklist.md（本番デプロイチェックリスト・バックアップ・監視メモ）
