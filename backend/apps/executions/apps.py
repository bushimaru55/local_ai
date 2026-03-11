from django.apps import AppConfig


class ExecutionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.executions"
    label = "executions"
    verbose_name = "AI実行履歴・ジョブ"
