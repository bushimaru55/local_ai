# フェーズ9 本番デプロイチェックリスト

本番運用前に確認・設定する項目と、バックアップ・監視のメモ。

---

## 1. 環境変数（本番）

| 変数 | 推奨値 | 備考 |
|------|--------|------|
| DJANGO_SETTINGS_MODULE | config.settings.production | 必須 |
| SECRET_KEY | 強力な乱数（50文字以上） | 必須。推測困難なものを生成すること。 |
| DEBUG | False | 必須 |
| ALLOWED_HOSTS | 本番ドメイン・ホスト名（カンマ区切り） | * は避ける。 |
| CORS_ALLOW_ALL_ORIGINS | False | 推奨 |
| CORS_ALLOWED_ORIGINS | フロントのオリジン（カンマ区切り） | CORS を絞る場合 |
| POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD | DB 接続情報 | 必須 |
| DATABASE_HOST / DATABASE_PORT | DB ホスト・ポート | 必須 |
| CELERY_BROKER_URL | Redis URL 等 | 非同期タスクを使う場合 |
| LOG_LEVEL | WARNING または ERROR | 任意 |

---

## 2. 起動前チェック

- [ ] SECRET_KEY が本番用に設定されている（開発用の default でない）
- [ ] ALLOWED_HOSTS に本番ホストのみが含まれている
- [ ] DEBUG=False で起動している
- [ ] 静的ファイルの collectstatic 済み（STATIC_ROOT へ配信設定）
- [ ] DB マイグレーション適用済み（python manage.py migrate）
- [ ] 管理画面のスーパーユーザ作成済み

---

## 3. セキュリティメモ

- **API キー**: LLMProviderSetting.api_key は現状 DB に平文保存。本番では DB へのアクセス権限を限定し、将来的にフェーズ9.2 で暗号化を検討する。
- **HTTPS**: 本番は必ず HTTPS で提供すること。リバースプロキシで X-Forwarded-Proto を付与し、必要なら config.settings.production の SECURE_PROXY_SSL_HEADER / SECURE_SSL_REDIRECT を有効にする。
- **Integration events**: POST /api/integrations/<slug>/events/ は認証なし。Slack/Google Chat 利用時は署名検証を実装すること。

---

## 4. バックアップ

- **PostgreSQL**: 定期的なダンプ（pg_dump）またはストリーミングレプリケーションを運用で設定する。
- **メディア・静的ファイル**: 必要に応じて STATIC_ROOT やメディアのバックアップを取得する。
- **環境変数**: 本番で使う環境変数一覧を安全な場所に記録しておく（SECRET_KEY 等は秘匿）。

---

## 5. 監視

- **ヘルスチェック**: GET /api/health/ でアプリの生存確認ができる。ロードバランサーや監視ツールから定期アクセスする。
- **ログ**: 本番では LOG_LEVEL=WARNING 以上を推奨。エラーはログ集約ツールで確認する。
- **Execution**: 失敗した Execution（status=failed）を定期的に確認し、error_message から障害を追う。

---

## 6. レート制限（任意）

- API の濫用を防ぐため、本番では Nginx の limit_req や django-ratelimit 等でレート制限を検討する。
- 対象例: POST /api/chat/rooms/<id>/messages/、POST /api/integrations/<slug>/events/

---

## 参照

- systems/phase9-production-base.md（フェーズ9 スコープ・9.2〜9.5 の今後の対応）
