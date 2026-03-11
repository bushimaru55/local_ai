from rest_framework import serializers
from .models import Room, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "created_at"]
        read_only_fields = ["id", "created_at"]


class RoomSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    provider_setting_name = serializers.SerializerMethodField()
    provider_type = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            "id", "title", "ai_app", "provider_setting", "provider_setting_name", "provider_type",
            "model_override", "created_at", "updated_at", "messages",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_provider_setting_name(self, obj):
        if not getattr(obj, "provider_setting_id", None):
            return None
        return getattr(obj.provider_setting, "name", None) if obj.provider_setting else None

    def get_provider_type(self, obj):
        if not getattr(obj, "provider_setting_id", None):
            return None
        return getattr(obj.provider_setting, "provider_type", None) if obj.provider_setting else None


class RoomCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ["id", "title", "ai_app", "provider_setting", "model_override", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class MessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "created_at"]
        read_only_fields = ["id", "created_at"]


class ExecutionLogSerializer(serializers.Serializer):
    """送信レスポンス用の実行ログ概要。Execution インスタンスまたは dict を渡す。"""
    id = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    model_used = serializers.CharField(read_only=True, allow_blank=True)
    provider_setting = serializers.IntegerField(read_only=True, allow_null=True)
    provider_type = serializers.CharField(read_only=True, allow_blank=True)
    completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    error_message = serializers.CharField(read_only=True, allow_blank=True)

    def to_representation(self, instance):
        if hasattr(instance, "id"):
            return {
                "id": instance.id,
                "status": instance.status,
                "model_used": getattr(instance, "model_used", "") or "",
                "provider_setting": getattr(instance, "provider_setting_id", None),
                "provider_type": getattr(instance, "provider_type", "") or "",
                "completed_at": getattr(instance, "completed_at", None),
                "error_message": getattr(instance, "error_message", "") or "",
            }
        return super().to_representation(instance)


class SendMessageResponseSerializer(serializers.Serializer):
    """POST /rooms/<id>/messages/ で user+LLM 送信したときのレスポンス。"""
    user_message = MessageSerializer(read_only=True)
    assistant_message = MessageSerializer(read_only=True, allow_null=True)
    execution = ExecutionLogSerializer(read_only=True)
