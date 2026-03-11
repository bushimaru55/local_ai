from django.db import models


class LLMProviderSetting(models.Model):
    """
    LLM 接続設定。Ollama / OpenAI / vLLM / OpenAI互換 などに対応。
    is_default は同時に1件のみ。api_key は一覧・詳細でマスク表示。
    usage_type: chat のみ / embedding のみ / 両方。embedding 用モデルは embedding_model に指定。
    """
    class ProviderType(models.TextChoices):
        OLLAMA = "ollama", "Ollama"
        OPENAI = "openai", "OpenAI"
        VLLM = "vllm", "vLLM"
        OPENAI_COMPATIBLE = "openai_compatible", "OpenAI Compatible"

    class UsageType(models.TextChoices):
        CHAT = "chat", "Chat のみ"
        EMBEDDING = "embedding", "Embedding のみ"
        BOTH = "both", "Chat と Embedding"

    name = models.CharField("名前", max_length=255)
    description = models.TextField("説明", blank=True)
    provider_type = models.CharField(
        "プロバイダ種別",
        max_length=32,
        choices=ProviderType.choices,
    )
    usage_type = models.CharField(
        "利用用途",
        max_length=20,
        choices=UsageType.choices,
        default=UsageType.BOTH,
    )
    is_active = models.BooleanField("有効", default=True)
    is_default = models.BooleanField("デフォルトとして使用", default=False)

    base_url = models.CharField("Base URL", max_length=500, blank=True)
    api_key = models.CharField("API Key", max_length=500, blank=True)
    default_model = models.CharField("デフォルトモデル", max_length=255, blank=True)
    embedding_model = models.CharField(
        "Embedding モデル",
        max_length=255,
        blank=True,
        help_text="OpenAI: text-embedding-3-small 等。Ollama: nomic-embed-text 等。",
    )
    timeout_seconds = models.PositiveIntegerField("タイムアウト(秒)", default=120, null=True, blank=True)
    temperature_default = models.FloatField("デフォルト temperature", null=True, blank=True)
    extra_config = models.JSONField("追加設定", default=dict, blank=True)

    # 接続テスト結果
    last_tested_at = models.DateTimeField("最終テスト日時", null=True, blank=True)
    last_test_status = models.CharField("最終テスト結果", max_length=20, blank=True)  # success / failed
    last_test_message = models.TextField("最終テストメッセージ", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-updated_at"]
        verbose_name = "LLMプロバイダ設定"
        verbose_name_plural = "LLMプロバイダ設定"

    def __str__(self):
        return f"{self.name} ({self.get_provider_type_display()})"

    def api_key_masked(self) -> str:
        """一覧・詳細用。全文は返さない。"""
        key = self.api_key or ""
        if not key:
            return ""
        if len(key) <= 8:
            return "****"
        return key[:4] + "..." + key[-4:]

    api_key_masked.short_description = "API Key"

    def save(self, *args, **kwargs):
        if self.is_default:
            LLMProviderSetting.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)
