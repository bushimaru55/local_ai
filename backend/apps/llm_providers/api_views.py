from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from .models import LLMProviderSetting
from .serializers import LLMProviderSettingSerializer, LLMProviderSettingCreateUpdateSerializer
from .services import test_connection


class LLMProviderSettingViewSet(viewsets.ModelViewSet):
    """LLM プロバイダ設定の CRUD と有効化・デフォルト切替・接続テスト。管理用のため IsAdminUser。"""
    queryset = LLMProviderSetting.objects.all()
    permission_classes = [IsAdminUser]

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return LLMProviderSettingSerializer
        return LLMProviderSettingCreateUpdateSerializer

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        instance = ser.save()
        return Response(LLMProviderSettingSerializer(instance).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        ser = self.get_serializer(instance, data=request.data, partial=partial)
        ser.is_valid(raise_exception=True)
        instance = ser.save()
        return Response(LLMProviderSettingSerializer(instance).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        obj = self.get_object()
        obj.is_active = True
        obj.save(update_fields=["is_active", "updated_at"])
        return Response(LLMProviderSettingSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="deactivate")
    def deactivate(self, request, pk=None):
        obj = self.get_object()
        obj.is_active = False
        obj.save(update_fields=["is_active", "updated_at"])
        return Response(LLMProviderSettingSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        obj = self.get_object()
        LLMProviderSetting.objects.filter(is_default=True).update(is_default=False)
        obj.is_default = True
        obj.save(update_fields=["is_default", "updated_at"])
        return Response(LLMProviderSettingSerializer(obj).data)

    @action(detail=True, methods=["post"], url_path="test-connection")
    def test_connection_action(self, request, pk=None):
        obj = self.get_object()
        result = test_connection(obj)
        return Response(
            {
                "success": result["success"],
                "message": result["message"],
                "last_tested_at": obj.last_tested_at,
                "last_test_status": obj.last_test_status,
                "last_test_message": obj.last_test_message,
            }
        )
