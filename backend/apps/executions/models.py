from django.db import models
from django.conf import settings


class Execution(models.Model):
    """AI実行1件。非同期ジョブとして Celery で実行。"""
    class Status(models.TextChoices):
        PENDING = "pending", "pending"
        RUNNING = "running", "running"
        SUCCESS = "success", "success"
        FAILED = "failed", "failed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    app = models.ForeignKey(
        "ai_apps.AppDefinition",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executions",
    )
    room = models.ForeignKey(
        "chat.Room",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executions",
    )
    provider_setting = models.ForeignKey(
        "llm_providers.LLMProviderSetting",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executions",
    )
    provider_type = models.CharField("プロバイダ種別", max_length=32, blank=True)
    prompt = models.TextField()
    model_used = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    input_excerpt = models.CharField(max_length=500, blank=True)
    output_excerpt = models.CharField(max_length=500, blank=True)
    celery_task_id = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Execution {self.id} ({self.status})"
