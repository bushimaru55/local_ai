# フェーズ8: 外部チャネル連携の基盤（Integration Layer）

## 目的

- 外部チャネル（Slack / Google Chat 等）からのイベントを安全に受け、既存の AppDefinition / Room / Message / Execution に橋渡しする土台を整える。
- チャネル固有実装を chat や executions に埋め込まず、integration レイヤとして分離する。
- allowlist / routing / event log の基本概念を導入し、今後の Slack / Google Chat 本実装に備える。

## 背景

- フェーズ2〜7 で AI アプリ実行基盤・RAG・hybrid search が完成している。
- チャットは Room / Message + send_message_and_generate_reply で実行され、Execution に結果が残る。
- 外部チャネル連携では「受信イベント → 正規化 → 許可判定 → ルーティング → 既存チャット実行」の流れで、既存ロジックを再利用する。

## モデル構成

| モデル | 役割 |
|--------|------|
| **Integration** | 外部チャネル連携の設定。slug, integration_type (slack / google_chat / webhook_generic), app_definition (デフォルトアプリ), internal_owner, allowlist_mode, config, signing_secret 等。 |
| **IntegrationRoute** | どのイベントをどの AI アプリへ流すか。route_type: default / channel / keyword / user_group。route_key, app_definition, priority。 |
| **ExternalIdentity** | 外部ユーザー・ルームの識別と allowlist/block。external_user_id, external_room_id, is_allowed, is_blocked。 |
| **IntegrationConversationBinding** | 外部 (integration, app, external_room_id, external_user_id, external_thread_id) と内部 Room の 1:1 対応。 |
| **IntegrationEventLog** | 受信イベントのログ。event_type, payload_json, normalized_text, status (received / ignored / routed / processed / failed), routing_reason, related_room, related_execution。 |

## Routing の考え方

1. **channel 一致**: external_room_id が IntegrationRoute (route_type=channel, route_key=external_room_id) と一致すればその app_definition を使用。
2. **keyword 一致**: 正規化テキストに IntegrationRoute (route_type=keyword) の route_key が含まれればその app_definition を使用。
3. **default route**: IntegrationRoute (route_type=default) の app_definition。
4. **integration default**: Integration.app_definition。
5. いずれも無ければ **no_route** で処理しない（ignored）。

判定理由は IntegrationEventLog.routing_reason および API レスポンスの reason に残す。

## Allowlist の考え方

- **allowlist_mode** (Integration): `allow_all` / `allowlist` / `deny_all`。
  - **allow_all**: ブロックされていない identity は許可。ExternalIdentity.is_blocked=True なら拒否。
  - **allowlist**: ExternalIdentity で is_allowed=True の組み合わせのみ許可。
  - **deny_all**: すべて拒否。
- 単位: integration の有効/無効、external_user_id / external_room_id 単位の許可・ブロック（ExternalIdentity で管理）。

## Webhook 処理フロー

1. **POST /api/integrations/<slug>/events/** で JSON body を受信。
2. Integration を slug で解決。無効または未存在なら 404 / 無視。
3. **Event log 作成** (status=received)。
4. **Normalizer** で共通形式 (NormalizedIntegrationEvent) に変換。失敗なら ignored。
5. **Allowlist 判定**。拒否なら event log を ignored に更新し終了。
6. テキストが空なら ignored。
7. **Router** で AppDefinition 解決。no_route なら ignored。
8. **ExternalIdentity** の upsert（last_seen_at 更新）。
9. **Bridge**: Binding で Room 取得または作成 → **send_message_and_generate_reply(room, text, owner)** で既存チャット実行。
10. Event log を processed / failed に更新。related_room, related_execution を記録。

## Room 紐づけ方針

- キー: (integration, app_definition, external_room_id, external_user_id, external_thread_id)。
- 同一キーで IntegrationConversationBinding が存在すればその Room を再利用。無ければ新規 Room 作成（owner=integration.internal_owner またはフォールバック User）し、Binding を作成。
- 将来スレッド単位で別 Room にしたい場合は external_thread_id を変えることで対応可能。

## 今回未対応の範囲

- Slack / Google Chat の本番完全連携（OAuth、署名検証、リッチ UI、添付ファイル、スレッド完全対応）。
- 双方向メッセージ同期の完成版。
- マルチワークスペースの高度運用。
- レート制限・監査基盤の完成版。

## 今後の Slack / Google Chat 拡張ポイント

- **Normalizer**: `normalizers.py` に `normalize_slack(payload)` / `normalize_google_chat(payload)` を追加し、POST 時に integration_type に応じて呼び分ける。
- **署名検証**: Integration.signing_secret を使い、request body の検証を events view の前段で行う。
- **返信送信**: Bridge の後、assistant メッセージを外部チャネルへ送る adapter（Slack API / Google Chat API 呼び出し）を別サービスで実装し、dispatcher または非同期タスクから呼ぶ。

## 設定・定数

- 特になし。Integration.config にチャネル固有の設定を JSON で持たせる想定。

## 参照

- development-phases.md（フェーズ8 定義）
- runbooks/phase8-verification.md（検証手順）
