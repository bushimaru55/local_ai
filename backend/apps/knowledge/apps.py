from django.apps import AppConfig


class KnowledgeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.knowledge"
    label = "knowledge"
    verbose_name = "ナレッジソース管理"

    def ready(self):
        import apps.knowledge.signals  # noqa: F401
