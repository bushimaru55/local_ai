from rest_framework import serializers
from .models import AppDefinition, AppPromptProfile
from apps.knowledge.models import KnowledgeSource


class AppPromptProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppPromptProfile
        fields = [
            "id", "app_definition",
            "identity_prompt", "behavior_prompt", "tool_policy_prompt",
            "memory_policy_prompt", "safety_prompt", "default_system_prompt",
            "is_active", "version",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "app_definition", "created_at", "updated_at"]


class AppDefinitionSerializer(serializers.ModelSerializer):
    provider_setting_name = serializers.SerializerMethodField()
    provider_type = serializers.SerializerMethodField()
    prompt_profile = serializers.SerializerMethodField()
    knowledge_sources_detail = serializers.SerializerMethodField()

    class Meta:
        model = AppDefinition
        fields = [
            "id", "name", "slug", "description", "is_active",
            "provider_setting", "provider_setting_name", "provider_type",
            "default_model", "knowledge_sources", "knowledge_sources_detail", "config",
            "prompt_profile",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_knowledge_sources_detail(self, obj):
        """knowledge_sources の簡易表示（id, title, slug, is_active）。既存 knowledge_sources（ID配列）はそのまま。"""
        try:
            return [
                {
                    "id": s.id,
                    "title": getattr(s, "title", "") or "",
                    "slug": getattr(s, "slug", "") or "",
                    "is_active": getattr(s, "is_active", True),
                }
                for s in obj.knowledge_sources.all()
            ]
        except Exception:
            return []

    def get_provider_setting_name(self, obj):
        if not obj.provider_setting_id:
            return None
        return getattr(obj.provider_setting, "name", None)

    def get_provider_type(self, obj):
        if not obj.provider_setting_id:
            return None
        return getattr(obj.provider_setting, "provider_type", None)

    def get_prompt_profile(self, obj):
        profile = getattr(obj, "prompt_profile", None)
        if profile is None:
            return None
        return AppPromptProfileSerializer(profile).data
