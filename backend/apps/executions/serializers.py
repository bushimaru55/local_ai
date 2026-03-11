from rest_framework import serializers
from .models import Execution


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Execution
        fields = [
            "id", "app", "prompt", "model_used", "status",
            "result", "error_message", "celery_task_id",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "result", "error_message",
            "celery_task_id", "created_at", "updated_at",
        ]


class ExecutionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Execution
        fields = ["id", "prompt", "model_used", "app", "created_at"]
        read_only_fields = ["id", "created_at"]
