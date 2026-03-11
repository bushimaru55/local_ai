from django.db import models


class AppDefinition(models.Model):
    """AIアプリ定義。provider_setting で既定 LLM を指定可能。"""
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    provider_setting = models.ForeignKey(
        "llm_providers.LLMProviderSetting",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="app_definitions",
    )
    default_model = models.CharField("デフォルトモデル", max_length=255, blank=True)
    knowledge_sources = models.ManyToManyField(
        "knowledge.KnowledgeSource",
        related_name="app_definitions",
        blank=True,
        verbose_name="ナレッジソース",
    )
    config = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "AIアプリ定義"
        verbose_name_plural = "AIアプリ定義"

    def __str__(self):
        return self.name


class AppPromptProfile(models.Model):
    """
    AIアプリの構造化ブートストラップ設定。
    人格・振る舞い・ツール方針・記憶方針・安全制約を分けて持ち、実行時に system prompt に組み立てる。
    将来: バージョン切替・RAG方針・チャネル別差分などへ拡張しやすい。
    """
    app_definition = models.OneToOneField(
        AppDefinition,
        on_delete=models.CASCADE,
        related_name="prompt_profile",
    )
    identity_prompt = models.TextField("アイデンティティ（このAIは何者か）", blank=True)
    behavior_prompt = models.TextField("振る舞い（どう振る舞うか）", blank=True)
    tool_policy_prompt = models.TextField("ツール方針（外部連携の扱い）", blank=True)
    memory_policy_prompt = models.TextField("記憶方針（会話履歴・記憶の扱い）", blank=True)
    safety_prompt = models.TextField("安全制約（禁止事項・回答ルール）", blank=True)
    default_system_prompt = models.TextField("その他（補完用自由記述）", blank=True)
    is_active = models.BooleanField("有効", default=True)
    version = models.CharField("バージョン", max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "アプリプロンプトプロフィール"
        verbose_name_plural = "アプリプロンプトプロフィール"

    def __str__(self):
        return f"{self.app_definition.name} のプロンプト"
