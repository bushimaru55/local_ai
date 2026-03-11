"""
外部チャネル連携の管理モデル。
Slack / Google Chat / 汎用 webhook を抽象化し、既存の AppDefinition / Room / Message / Execution に橋渡しする。
"""
from django.db import models
from django.conf import settings


class Integration(models.Model):
    """外部チャネル連携の設定本体。Slack / Google Chat / webhook_generic などの接続単位。"""
    class IntegrationType(models.TextChoices):
        SLACK = "slack", "Slack"
        GOOGLE_CHAT = "google_chat", "Google Chat"
        WEBHOOK_GENERIC = "webhook_generic", "Webhook (汎用)"

    name = models.CharField("名前", max_length=255)
    slug = models.SlugField("スラグ", max_length=100, unique=True)
    integration_type = models.CharField(
        "種別",
        max_length=32,
        choices=IntegrationType.choices,
        default=IntegrationType.WEBHOOK_GENERIC,
    )
    app_definition = models.ForeignKey(
        "ai_apps.AppDefinition",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integrations",
        verbose_name="デフォルト AI アプリ",
        help_text="ルート未一致時のデフォルトアプリ",
    )
    internal_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_owned",
        verbose_name="内部オーナー",
        help_text="この連携で作成する Room の owner。未設定時はシステム既定ユーザを使用",
    )
    is_active = models.BooleanField("有効", default=True)
    is_default = models.BooleanField("同一種別でのデフォルト", default=False)
    allowlist_mode = models.CharField(
        "許可リストモード",
        max_length=20,
        choices=[
            ("allow_all", "全許可（ブロックのみチェック）"),
            ("allowlist", "許可リストのみ許可"),
            ("deny_all", "全拒否"),
        ],
        default="allow_all",
    )
    config = models.JSONField("設定", default=dict, blank=True)
    signing_secret = models.CharField("署名用シークレット", max_length=255, blank=True)
    allowed_workspace_ids = models.JSONField(
        "許可ワークスペース ID 一覧",
        default=list,
        blank=True,
        help_text="空なら全許可。Slack: workspace_id, Google Chat: 空間 ID 等",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-updated_at"]
        verbose_name = "外部チャネル連携"
        verbose_name_plural = "外部チャネル連携"

    def __str__(self):
        return f"{self.name} ({self.get_integration_type_display()})"


class IntegrationRoute(models.Model):
    """どの外部イベントをどの AI アプリへ流すかのルール。"""
    class RouteType(models.TextChoices):
        DEFAULT = "default", "デフォルト"
        CHANNEL = "channel", "チャネル"
        KEYWORD = "keyword", "キーワード"
        USER_GROUP = "user_group", "ユーザーグループ"

    integration = models.ForeignKey(
        Integration,
        on_delete=models.CASCADE,
        related_name="routes",
    )
    route_type = models.CharField(
        "ルート種別",
        max_length=20,
        choices=RouteType.choices,
        default=RouteType.DEFAULT,
    )
    route_key = models.CharField(
        "ルートキー",
        max_length=255,
        blank=True,
        help_text="channel: external_room_id, keyword: 含まれる文字列",
    )
    app_definition = models.ForeignKey(
        "ai_apps.AppDefinition",
        on_delete=models.CASCADE,
        related_name="integration_routes",
    )
    prompt_profile_override = models.ForeignKey(
        "ai_apps.AppPromptProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_routes",
        verbose_name="プロンプトプロフィール上書き",
    )
    is_active = models.BooleanField("有効", default=True)
    priority = models.PositiveIntegerField("優先度（大きいほど先に評価）", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-priority", "id"]
        verbose_name = "連携ルート"
        verbose_name_plural = "連携ルート"
        unique_together = [["integration", "route_type", "route_key"]]

    def __str__(self):
        return f"{self.integration.name} / {self.get_route_type_display()} / {self.route_key or '-'}"


class ExternalIdentity(models.Model):
    """外部チャネル上のユーザー・部屋を識別し、allowlist / block 制御する。"""
    integration = models.ForeignKey(
        Integration,
        on_delete=models.CASCADE,
        related_name="external_identities",
    )
    external_user_id = models.CharField("外部ユーザー ID", max_length=255, blank=True)
    external_user_name = models.CharField("外部ユーザー名", max_length=255, blank=True)
    external_room_id = models.CharField("外部ルーム ID", max_length=255, blank=True)
    external_room_name = models.CharField("外部ルーム名", max_length=255, blank=True)
    raw_meta = models.JSONField("生メタ（任意）", default=dict, blank=True)
    is_allowed = models.BooleanField(
        "許可",
        default=True,
        help_text="allowlist モード時のみ参照。False なら拒否",
    )
    is_blocked = models.BooleanField("ブロック", default=False)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen_at"]
        verbose_name = "外部アイデンティティ"
        verbose_name_plural = "外部アイデンティティ"

    def __str__(self):
        return f"{self.external_user_id or '?'} @ {self.external_room_id or '?'}"


class IntegrationConversationBinding(models.Model):
    """外部チャネル上の会話と内部 Room の対応。"""
    integration = models.ForeignKey(
        Integration,
        on_delete=models.CASCADE,
        related_name="conversation_bindings",
    )
    app_definition = models.ForeignKey(
        "ai_apps.AppDefinition",
        on_delete=models.CASCADE,
        related_name="integration_bindings",
    )
    external_room_id = models.CharField("外部ルーム ID", max_length=255)
    external_user_id = models.CharField("外部ユーザー ID", max_length=255, blank=True)
    external_thread_id = models.CharField("外部スレッド ID", max_length=255, blank=True)
    room = models.OneToOneField(
        "chat.Room",
        on_delete=models.CASCADE,
        related_name="integration_binding",
    )
    is_active = models.BooleanField("有効", default=True)
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]
        verbose_name = "連携会話紐づけ"
        verbose_name_plural = "連携会話紐づけ"
        unique_together = [
            ["integration", "app_definition", "external_room_id", "external_user_id", "external_thread_id"],
        ]

    def __str__(self):
        return f"{self.external_room_id} -> Room#{self.room_id}"


class IntegrationEventLog(models.Model):
    """受信イベントのログ。障害解析・重複防止用。"""
    class EventStatus(models.TextChoices):
        RECEIVED = "received", "受信"
        IGNORED = "ignored", "無視"
        ROUTED = "routed", "ルート解決済"
        PROCESSED = "processed", "処理完了"
        FAILED = "failed", "失敗"

    integration = models.ForeignKey(
        Integration,
        on_delete=models.CASCADE,
        related_name="event_logs",
    )
    event_type = models.CharField("イベント種別", max_length=64, blank=True)
    external_event_id = models.CharField("外部イベント ID", max_length=255, blank=True)
    external_user_id = models.CharField("外部ユーザー ID", max_length=255, blank=True)
    external_room_id = models.CharField("外部ルーム ID", max_length=255, blank=True)
    external_thread_id = models.CharField("外部スレッド ID", max_length=255, blank=True)
    payload_json = models.JSONField("受信 payload", default=dict, blank=True)
    normalized_text = models.TextField("正規化テキスト", blank=True)
    status = models.CharField(
        "状態",
        max_length=20,
        choices=EventStatus.choices,
        default=EventStatus.RECEIVED,
    )
    error_message = models.TextField(blank=True)
    related_room = models.ForeignKey(
        "chat.Room",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_event_logs",
    )
    related_execution = models.ForeignKey(
        "executions.Execution",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_event_logs",
    )
    routing_reason = models.CharField("ルーティング理由", max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "連携イベントログ"
        verbose_name_plural = "連携イベントログ"

    def __str__(self):
        return f"{self.event_type} #{self.id} ({self.status})"
