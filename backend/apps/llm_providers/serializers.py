from rest_framework import serializers
from .models import LLMProviderSetting


class LLMProviderSettingSerializer(serializers.ModelSerializer):
    """一覧・詳細用。api_key は返さず api_key_masked のみ。"""
    api_key_masked = serializers.SerializerMethodField()

    class Meta:
        model = LLMProviderSetting
        fields = [
            "id", "name", "description", "provider_type", "usage_type", "is_active", "is_default",
            "base_url", "api_key_masked", "default_model", "embedding_model", "timeout_seconds",
            "temperature_default", "extra_config",
            "last_tested_at", "last_test_status", "last_test_message",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "last_tested_at", "last_test_status", "last_test_message",
            "created_at", "updated_at",
        ]

    def get_api_key_masked(self, obj):
        return obj.api_key_masked()


class LLMProviderSettingCreateUpdateSerializer(serializers.ModelSerializer):
    """作成・更新用。api_key は write_only。空なら既存を維持（更新時）。"""

    class Meta:
        model = LLMProviderSetting
        fields = [
            "id", "name", "description", "provider_type", "usage_type", "is_active", "is_default",
            "base_url", "api_key", "default_model", "embedding_model", "timeout_seconds",
            "temperature_default", "extra_config",
            "last_tested_at", "last_test_status", "last_test_message",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "last_tested_at", "last_test_status", "last_test_message",
            "created_at", "updated_at",
        ]
        extra_kwargs = {"api_key": {"write_only": True, "required": False}}

    def update(self, instance, validated_data):
        api_key = validated_data.pop("api_key", None)
        if api_key is not None and str(api_key).strip() != "":
            instance.api_key = str(api_key).strip()
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance
