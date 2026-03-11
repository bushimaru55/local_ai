from rest_framework import viewsets, status
from rest_framework.response import Response

from .models import Execution
from .serializers import ExecutionSerializer, ExecutionCreateSerializer
from .tasks import run_llm_execution


class ExecutionViewSet(viewsets.ModelViewSet):
    """実行履歴の一覧・取得・作成。作成時に Celery タスクを投入。"""
    def get_queryset(self):
        return Execution.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == "create":
            return ExecutionCreateSerializer
        return ExecutionSerializer

    def perform_create(self, serializer):
        instance = serializer.save(user=self.request.user)
        task = run_llm_execution.delay(instance.id)
        instance.celery_task_id = task.id
        instance.save(update_fields=["celery_task_id"])

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        self.perform_create(ser)
        return Response(
            ExecutionSerializer(ser.instance).data,
            status=status.HTTP_201_CREATED,
        )
