from django.contrib import admin
from .models import Execution


@admin.register(Execution)
class ExecutionAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "room", "provider_setting", "provider_type", "status", "model_used", "created_at", "completed_at"]
    list_filter = ["status", "created_at"]
    search_fields = ["prompt", "user__username"]
    readonly_fields = ["celery_task_id", "result", "error_message", "input_excerpt", "output_excerpt", "created_at", "updated_at", "completed_at"]
