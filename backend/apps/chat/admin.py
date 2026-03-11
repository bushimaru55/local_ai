from django.contrib import admin
from .models import Room, Message


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "owner", "ai_app", "provider_setting", "model_override", "created_at", "updated_at"]
    list_filter = ["created_at"]
    search_fields = ["title", "owner__username"]
    autocomplete_fields = ["ai_app", "provider_setting"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["id", "room", "role", "content_preview", "created_at"]
    list_filter = ["role", "created_at"]

    def content_preview(self, obj):
        return (obj.content or "")[:80] + ("..." if len(obj.content or "") > 80 else "")

    content_preview.short_description = "content"
