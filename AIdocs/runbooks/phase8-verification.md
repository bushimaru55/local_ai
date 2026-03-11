# フェーズ8 外部チャネル連携基盤 検証手順

## 目的

Integration Layer が要件どおり動作することを確認する。既存チャット機能に影響がないことも確認する。

## 前提条件

- Django マイグレーション適用済み: `python manage.py migrate integrations`
- 少なくとも 1 つの AI アプリ（AppDefinition）が存在する（例: phase7-verify）
- テスト用ユーザが存在し、Integration.internal_owner に設定可能

## 1. 管理画面での確認

1. 管理画面にログインし、**外部チャネル連携** を開く。
2. **新規追加**: 名前「検証用 Webhook」、スラグ「phase8-verify」、種別「Webhook (汎用)」、デフォルト AI アプリに既存アプリを選択、内部オーナーにユーザを選択、許可リストモード「全許可」、有効にチェック。保存。
3. **連携ルート**（任意）: 上記連携にルートを追加。例: ルート種別「デフォルト」、ルートキー空、上記アプリ、優先度 0。または channel / keyword ルートを追加して優先度を高くする。
4. **外部チャネル連携** 一覧で「検証用 Webhook」が表示されることを確認。

## 2. Event endpoint の動作確認

### 2.1 最小 payload で処理されること

```bash
curl -s -X POST -H "Content-Type: application/json" -d "{\"text\": \"こんにちは\"}" \
  "http://localhost:8080/api/integrations/phase8-verify/events/"
```

期待: `received: true`, `processed: true` または `ignored: false` かつ `reason` が default_route または integration_default。`event_log_id` が整数。LLM が動く環境なら `room_id`, `execution_id` も返る。

### 2.2 無効な integration で 404

```bash
curl -s -X POST -H "Content-Type: application/json" -d "{\"text\": \"hi\"}" \
  "http://localhost:8080/api/integrations/nonexistent/events/"
```

期待: HTTP 404, `reason: integration_not_found`。

### 2.3 空テキストで無視されること

```bash
curl -s -X POST -H "Content-Type: application/json" -d "{\"text\": \"\"}" \
  "http://localhost:8080/api/integrations/phase8-verify/events/"
```

期待: `ignored: true`, `reason: empty_text`。

### 2.4 デフォルトアプリ未設定で no_route

Integration の「デフォルト AI アプリ」を空にし、ルートも削除した状態で同じ POST を送る。期待: `ignored: true`, `reason: no_route`。

## 3. Allowlist の確認

- Integration の許可リストモードを「許可リストのみ許可」に変更。ルート・デフォルトアプリは設定済みのまま。
- 同じ payload で POST。期待: `ignored: true`, `reason: allowlist_no_match`。
- 管理画面で **外部アイデンティティ** を 1 件追加: 該当 Integration、external_user_id / external_room_id を payload で使う値（または空）、許可にチェック。再度 POST。期待: `processed: true` またはルート解決されること。

## 4. Routing の確認

- **Channel ルート**: ルート種別「チャネル」、ルートキー「R-test-1」、別の AppDefinition を指定、優先度 10。payload に `"room_id": "R-test-1"`, `"text": "test"` を付与。期待: 指定したアプリの Room が使われる（event_log の related_room で確認）。
- **Keyword ルート**: ルート種別「キーワード」、ルートキー「問い合わせ」、別の AppDefinition、優先度 5。payload に `"text": "問い合わせです"`。期待: そのアプリにルートされる。

## 5. 既存チャットへの影響なし

- 通常のチャット API（POST /api/chat/rooms/<id>/messages/）でメッセージ送信し、応答と Execution が従来どおり返ることを確認。
- RAG / hybrid search は変更していないため、既存 preview API と実チャットで従来どおり動作することを確認。

## 6. 判定基準

| 項目 | 判定 |
|------|------|
| 管理画面で Integration / Route / EventLog が確認できる | OK/NG |
| POST /api/integrations/<slug>/events/ で received かつ processed または reason が分かる | OK/NG |
| 無効・未存在 slug で 404 | OK/NG |
| 空テキストで ignored | OK/NG |
| Allowlist で拒否されるケースで ignored | OK/NG |
| Routing で app が解決され、Room が作成/取得される | OK/NG |
| 既存チャット API に影響なし | OK/NG |

## 7. 変更ファイル一覧（フェーズ8）

- backend/apps/integrations/* （新規 app）
- backend/config/settings/base.py（INSTALLED_APPS）
- backend/config/api_urls.py（include integrations）
- AIdocs/systems/phase8-integration-layer.md
- AIdocs/runbooks/phase8-verification.md
- AIdocs/INDEX.md, development-phases.md
