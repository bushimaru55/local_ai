# AI Application Platform（ローカル開発環境）

Django を中核にしたマルチアプリの AI プラットフォームを、Docker Compose で起動するための初期構成です。  
LLM は Django に内包せず、Ollama を別コンテナで動かし HTTP で呼び出します。将来 vLLM 等へ差し替えしやすいよう、Django 側に LLM 抽象層を設けています。

---

## サービス一覧と役割

| サービス | 役割 |
|----------|------|
| **db** | PostgreSQL 16。Django の永続データ保存。 |
| **redis** | キュー・キャッシュ。Celery のブローカー。 |
| **web** | Django 開発サーバー (runserver)。アプリ・API。 |
| **worker** | Celery worker。非同期タスク実行。 |
| **nginx** | リバースプロキシ。ホスト 8080 → web:8000。 |
| **ollama** | ローカル LLM ランタイム。Django から HTTP で利用。 |

---

## ディレクトリ構成

```
/
  docker-compose.yml
  .env.example
  .gitignore
  README.md
  data/                 # 永続データ用（必要に応じてマウント）
  backend/
    Dockerfile
    requirements.txt
    manage.py
    config/             # Django プロジェクト
      settings/         # base.py / local.py
      celery.py, urls.py, wsgi.py, asgi.py
    apps/
      accounts/         # ユーザー・認証拡張
      ai_apps/          # AIアプリ定義・設定
      chat/             # チャット・会話履歴
      knowledge/        # ナレッジソース管理
      executions/       # AI実行履歴・ジョブ
    core/
      llm/              # LLM 抽象層（Ollama / 将来 vLLM 等）
      utils/
  nginx/
    default.conf
```

---

## 初回セットアップ手順

### 1. リポジトリをクローン or 本ディレクトリにいることを確認

```bash
cd d:\MindBridge\local_ai
```

### 2. .env の作成

```bash
copy .env.example .env
```

`.env` を開き、少なくとも **POSTGRES_PASSWORD** を設定する（必須）。  
本番では **SECRET_KEY** も必ず変更すること。

### 3. Docker Compose で起動

```bash
docker compose up -d --build
```

成功時: db, redis, ollama, web, worker, nginx が起動する。

### 4. Django のマイグレーションとスーパーユーザー

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

### 5. Ollama でモデルを取得（初回のみ）

コンテナ内で軽量モデルを pull する例:

```bash
docker compose exec ollama ollama pull llama3.2:3b
```

別のモデルを使う場合は `.env` の `OLLAMA_MODEL` を変更する（例: `llama3.2:1b`, `mistral` など）。

---

## .env の主な項目

| 変数 | 説明 | 例 |
|------|------|-----|
| POSTGRES_PASSWORD | DB パスワード（必須） | （任意の文字列） |
| SECRET_KEY | Django 秘密鍵 | 本番では必ず変更 |
| DEBUG | デバッグモード | 1 |
| LLM_PROVIDER | LLM プロバイダ | ollama |
| OLLAMA_BASE_URL | Ollama API の URL | http://ollama:11434 |
| OLLAMA_MODEL | 利用するモデル名 | llama3.2:3b |

---

## 起動・停止

- **起動**: `docker compose up -d`
- **停止**: `docker compose down`
- **ログ**: `docker compose logs -f web` など

---

## 動作確認

1. **ヘルス**: ブラウザで `http://localhost:8080/health/` → `{"status":"ok"}`
2. **API ヘルス**: `http://localhost:8080/api/health/` → `{"status":"ok", "database":"ok", ...}`
3. **管理画面**: `http://localhost:8080/admin/` で createsuperuser のアカウントでログイン
4. **エンドユーザー向けチャット**: `http://localhost:8080/app/` で同じユーザーでログインし、アプリ選択・ルーム作成・チャットを GUI で操作可能（API 不要）
5. **Django 直**: `http://localhost:8000` はコンテナ内のみ。通常は 8080（nginx 経由）でアクセス

---

## API 一覧（認証: Token を Header に付与）

| メソッド | パス | 説明 |
|----------|------|------|
| GET | `/api/health/` | ヘルス（認証不要） |
| POST | `/api/auth/login/` | ログイン。Body: `{"username","password"}` → `{"token":"..."}`（認証不要） |
| POST | `/api/chat/test/` | LLM 疎通テスト。Body: `{"messages":[...], "model": null}` |
| GET/POST | `/api/chat/rooms/` | ルーム一覧・作成 |
| GET/PUT/PATCH/DELETE | `/api/chat/rooms/<id>/` | ルーム詳細・更新・削除 |
| POST | `/api/chat/rooms/<id>/messages/` | ルームにメッセージ追加 |
| GET | `/api/chat/messages/?room=<id>` | メッセージ一覧（任意で room 指定） |
| GET/POST | `/api/ai-apps/` | AIアプリ定義一覧・作成（`?active_only=1` で有効のみ） |
| GET/PUT/PATCH/DELETE | `/api/ai-apps/<slug>/` | AIアプリ定義詳細・更新・削除 |
| GET/POST | `/api/executions/` | 実行履歴一覧・新規投入（POST で Celery タスク起動） |
| GET | `/api/executions/<id>/` | 実行詳細・ステータス確認 |
| GET/POST | `/api/llm-providers/` | LLMプロバイダ設定一覧・作成（管理用・要 staff） |
| GET/PUT/PATCH/DELETE | `/api/llm-providers/<id>/` | 設定詳細・更新・削除 |
| POST | `/api/llm-providers/<id>/activate/` | 有効化 |
| POST | `/api/llm-providers/<id>/deactivate/` | 無効化 |
| POST | `/api/llm-providers/<id>/set-default/` | デフォルトに設定 |
| POST | `/api/llm-providers/<id>/test-connection/` | 接続テスト |

**認証**: ログインで取得したトークンをヘッダーに付与する。  
`Authorization: Token <token>`  
LLM プロバイダ API は **管理者（is_staff）** のみ利用可能。

**LLM 利用優先順位**: 1) 明示指定 2) DB の「デフォルト」設定（is_default=True） 3) .env の OLLAMA_* 等。

---

## よくあるトラブル

- **POSTGRES_PASSWORD が未設定**: `.env` に `POSTGRES_PASSWORD=...` を必ず書く。
- **web が起動しない**: `docker compose logs web` で DB 接続エラーや migrate 未実行を確認。先に `migrate` と `createsuperuser` を実行する。
- **Ollama が遅い / 落ちる**: モデルが重い場合は `llama3.2:1b` など軽いモデルに変更。GPU を使う場合は docker-compose の ollama の `deploy.resources` を有効化し、NVIDIA Container Toolkit を入れる。
- **ポート競合**: 8080 が使われている場合は `docker-compose.yml` の nginx の `ports` を変更（例: `"8081:80"`）。

---

## 今後の拡張候補

- RAG: knowledge アプリでドキュメント取り込み・ベクトル検索
- チャット送信時に LLM で返答を生成し、assistant メッセージとして保存
- vLLM / OpenAI 互換 API の追加: `core/llm` に新 provider を実装し `LLM_PROVIDER` で切り替え
- 実行ジョブのキャンセル・再試行 API

---

## ライセンス・注意

本構成はローカル開発用です。本番では DEBUG を無効化し、SECRET_KEY・POSTGRES_PASSWORD を強固にし、静的ファイル配信・HTTPS・ワーカー数などを適宜調整してください。
