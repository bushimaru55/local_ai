# Generated manually for Phase 8 integration layer.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("ai_apps", "0004_appdefinition_knowledge_sources"),
        ("chat", "0003_room_provider_setting_model_override"),
        ("executions", "0003_execution_provider_setting_provider_type"),
    ]

    operations = [
        migrations.CreateModel(
            name="Integration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255, verbose_name="名前")),
                ("slug", models.SlugField(max_length=100, unique=True, verbose_name="スラグ")),
                ("integration_type", models.CharField(
                    choices=[("slack", "Slack"), ("google_chat", "Google Chat"), ("webhook_generic", "Webhook (汎用)")],
                    default="webhook_generic",
                    max_length=32,
                    verbose_name="種別",
                )),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("is_default", models.BooleanField(default=False, verbose_name="同一種別でのデフォルト")),
                ("allowlist_mode", models.CharField(
                    choices=[
                        ("allow_all", "全許可（ブロックのみチェック）"),
                        ("allowlist", "許可リストのみ許可"),
                        ("deny_all", "全拒否"),
                    ],
                    default="allow_all",
                    max_length=20,
                    verbose_name="許可リストモード",
                )),
                ("config", models.JSONField(blank=True, default=dict, verbose_name="設定")),
                ("signing_secret", models.CharField(blank=True, max_length=255, verbose_name="署名用シークレット")),
                ("allowed_workspace_ids", models.JSONField(
                    blank=True,
                    default=list,
                    help_text="空なら全許可。Slack: workspace_id, Google Chat: 空間 ID 等",
                    verbose_name="許可ワークスペース ID 一覧",
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("app_definition", models.ForeignKey(
                    blank=True,
                    help_text="ルート未一致時のデフォルトアプリ",
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="integrations",
                    to="ai_apps.appdefinition",
                    verbose_name="デフォルト AI アプリ",
                )),
                ("internal_owner", models.ForeignKey(
                    blank=True,
                    help_text="この連携で作成する Room の owner。未設定時はシステム既定ユーザを使用",
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="integration_owned",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="内部オーナー",
                )),
            ],
            options={
                "verbose_name": "外部チャネル連携",
                "verbose_name_plural": "外部チャネル連携",
                "ordering": ["-is_default", "-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="IntegrationRoute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("route_type", models.CharField(
                    choices=[
                        ("default", "デフォルト"),
                        ("channel", "チャネル"),
                        ("keyword", "キーワード"),
                        ("user_group", "ユーザーグループ"),
                    ],
                    default="default",
                    max_length=20,
                    verbose_name="ルート種別",
                )),
                ("route_key", models.CharField(
                    blank=True,
                    help_text="channel: external_room_id, keyword: 含まれる文字列",
                    max_length=255,
                    verbose_name="ルートキー",
                )),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("priority", models.PositiveIntegerField(default=0, verbose_name="優先度（大きいほど先に評価）")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("app_definition", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="integration_routes",
                    to="ai_apps.appdefinition",
                )),
                ("integration", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="routes",
                    to="integrations.integration",
                )),
                ("prompt_profile_override", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="integration_routes",
                    to="ai_apps.apppromptprofile",
                    verbose_name="プロンプトプロフィール上書き",
                )),
            ],
            options={
                "verbose_name": "連携ルート",
                "verbose_name_plural": "連携ルート",
                "ordering": ["-priority", "id"],
                "unique_together": {("integration", "route_type", "route_key")},
            },
        ),
        migrations.CreateModel(
            name="ExternalIdentity",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("external_user_id", models.CharField(blank=True, max_length=255, verbose_name="外部ユーザー ID")),
                ("external_user_name", models.CharField(blank=True, max_length=255, verbose_name="外部ユーザー名")),
                ("external_room_id", models.CharField(blank=True, max_length=255, verbose_name="外部ルーム ID")),
                ("external_room_name", models.CharField(blank=True, max_length=255, verbose_name="外部ルーム名")),
                ("raw_meta", models.JSONField(blank=True, default=dict, verbose_name="生メタ（任意）")),
                ("is_allowed", models.BooleanField(
                    default=True,
                    help_text="allowlist モード時のみ参照。False なら拒否",
                    verbose_name="許可",
                )),
                ("is_blocked", models.BooleanField(default=False, verbose_name="ブロック")),
                ("first_seen_at", models.DateTimeField(auto_now_add=True)),
                ("last_seen_at", models.DateTimeField(auto_now=True)),
                ("integration", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="external_identities",
                    to="integrations.integration",
                )),
            ],
            options={
                "verbose_name": "外部アイデンティティ",
                "verbose_name_plural": "外部アイデンティティ",
                "ordering": ["-last_seen_at"],
            },
        ),
        migrations.CreateModel(
            name="IntegrationEventLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(blank=True, max_length=64, verbose_name="イベント種別")),
                ("external_event_id", models.CharField(blank=True, max_length=255, verbose_name="外部イベント ID")),
                ("external_user_id", models.CharField(blank=True, max_length=255, verbose_name="外部ユーザー ID")),
                ("external_room_id", models.CharField(blank=True, max_length=255, verbose_name="外部ルーム ID")),
                ("external_thread_id", models.CharField(blank=True, max_length=255, verbose_name="外部スレッド ID")),
                ("payload_json", models.JSONField(blank=True, default=dict, verbose_name="受信 payload")),
                ("normalized_text", models.TextField(blank=True, verbose_name="正規化テキスト")),
                ("status", models.CharField(
                    choices=[
                        ("received", "受信"),
                        ("ignored", "無視"),
                        ("routed", "ルート解決済"),
                        ("processed", "処理完了"),
                        ("failed", "失敗"),
                    ],
                    default="received",
                    max_length=20,
                    verbose_name="状態",
                )),
                ("error_message", models.TextField(blank=True)),
                ("routing_reason", models.CharField(blank=True, max_length=255, verbose_name="ルーティング理由")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("integration", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="event_logs",
                    to="integrations.integration",
                )),
                ("related_execution", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="integration_event_logs",
                    to="executions.execution",
                )),
                ("related_room", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="integration_event_logs",
                    to="chat.room",
                )),
            ],
            options={
                "verbose_name": "連携イベントログ",
                "verbose_name_plural": "連携イベントログ",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="IntegrationConversationBinding",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("external_room_id", models.CharField(max_length=255, verbose_name="外部ルーム ID")),
                ("external_user_id", models.CharField(blank=True, max_length=255, verbose_name="外部ユーザー ID")),
                ("external_thread_id", models.CharField(blank=True, max_length=255, verbose_name="外部スレッド ID")),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("last_message_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("app_definition", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="integration_bindings",
                    to="ai_apps.appdefinition",
                )),
                ("integration", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="conversation_bindings",
                    to="integrations.integration",
                )),
                ("room", models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="integration_binding",
                    to="chat.room",
                )),
            ],
            options={
                "verbose_name": "連携会話紐づけ",
                "verbose_name_plural": "連携会話紐づけ",
                "ordering": ["-last_message_at", "-created_at"],
                "unique_together": {(
                    "integration",
                    "app_definition",
                    "external_room_id",
                    "external_user_id",
                    "external_thread_id",
                )},
            },
        ),
    ]
