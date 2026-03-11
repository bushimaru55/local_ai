from django.contrib import admin
from .models import (
    Integration,
    IntegrationRoute,
    ExternalIdentity,
    IntegrationConversationBinding,
    IntegrationEventLog,
)


@admin.register(Integration)
class IntegrationAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "integration_type", "is_active", "is_default", "allowlist_mode", "app_definition", "updated_at"]
    list_filter = ["integration_type", "is_active", "allowlist_mode"]
    search_fields = ["name", "slug"]
    raw_id_fields = ["app_definition", "internal_owner"]


@admin.register(IntegrationRoute)
class IntegrationRouteAdmin(admin.ModelAdmin):
    list_display = ["integration", "route_type", "route_key", "app_definition", "priority", "is_active"]
    list_filter = ["route_type", "is_active"]
    raw_id_fields = ["integration", "app_definition", "prompt_profile_override"]


@admin.register(ExternalIdentity)
class ExternalIdentityAdmin(admin.ModelAdmin):
    list_display = ["integration", "external_user_id", "external_room_id", "is_allowed", "is_blocked", "last_seen_at"]
    list_filter = ["is_allowed", "is_blocked"]
    search_fields = ["external_user_id", "external_room_id"]
    raw_id_fields = ["integration"]


@admin.register(IntegrationConversationBinding)
class IntegrationConversationBindingAdmin(admin.ModelAdmin):
    list_display = ["integration", "app_definition", "external_room_id", "room", "last_message_at", "is_active"]
    list_filter = ["is_active"]
    raw_id_fields = ["integration", "app_definition", "room"]


@admin.register(IntegrationEventLog)
class IntegrationEventLogAdmin(admin.ModelAdmin):
    list_display = ["id", "integration", "event_type", "status", "routing_reason", "created_at", "processed_at"]
    list_filter = ["status", "event_type"]
    readonly_fields = ["integration", "event_type", "external_event_id", "external_user_id", "external_room_id", "payload_json", "normalized_text", "status", "error_message", "routing_reason", "related_room", "related_execution", "created_at", "processed_at"]
    raw_id_fields = ["integration", "related_room", "related_execution"]
