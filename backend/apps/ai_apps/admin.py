from django.contrib import admin
from .models import AppDefinition, AppPromptProfile


class AppPromptProfileInline(admin.StackedInline):
    model = AppPromptProfile
    fk_name = "app_definition"
    extra = 0
    max_num = 1
    fields = [
        "identity_prompt", "behavior_prompt", "tool_policy_prompt",
        "memory_policy_prompt", "safety_prompt", "default_system_prompt",
        "is_active", "version",
    ]


@admin.register(AppDefinition)
class AppDefinitionAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "slug", "provider_setting", "default_model", "is_active", "created_at", "updated_at"]
    list_filter = ["is_active"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}
    autocomplete_fields = ["provider_setting"]
    filter_horizontal = ["knowledge_sources"]
    inlines = [AppPromptProfileInline]


@admin.register(AppPromptProfile)
class AppPromptProfileAdmin(admin.ModelAdmin):
    list_display = ["id", "app_definition", "is_active", "version", "updated_at"]
    list_filter = ["is_active"]
    search_fields = ["app_definition__name"]
    raw_id_fields = ["app_definition"]
    fields = [
        "app_definition", "identity_prompt", "behavior_prompt", "tool_policy_prompt",
        "memory_policy_prompt", "safety_prompt", "default_system_prompt",
        "is_active", "version", "created_at", "updated_at",
    ]
    readonly_fields = ["created_at", "updated_at"]
