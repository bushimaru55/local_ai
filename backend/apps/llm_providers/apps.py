from django.apps import AppConfig


class LlmProvidersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.llm_providers"
    label = "llm_providers"
    verbose_name = "LLMプロバイダ設定"
