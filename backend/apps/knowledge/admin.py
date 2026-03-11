from django.contrib import admin, messages

from .models import KnowledgeChunk, KnowledgeSource
from .services import (
    rebuild_chunks_for_knowledge_source,
    rebuild_embedding_for_chunk,
    rebuild_embeddings_for_source,
)


class KnowledgeChunkInline(admin.TabularInline):
    model = KnowledgeChunk
    extra = 0
    ordering = ["chunk_index"]
    readonly_fields = ["char_count", "embedding_model", "embedding_updated_at", "created_at", "updated_at"]
    fields = ["chunk_index", "content", "char_count", "is_active", "embedding_model", "embedding_updated_at", "created_at", "updated_at"]
    show_change_link = True


@admin.register(KnowledgeSource)
class KnowledgeSourceAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "slug", "is_active", "chunk_count_display", "updated_at"]
    list_filter = ["is_active"]
    search_fields = ["title", "slug", "description"]
    prepopulated_fields = {"slug": ["title"]}
    fields = ["title", "slug", "description", "content", "is_active", "created_at", "updated_at"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [KnowledgeChunkInline]
    actions = ["rebuild_chunks_action", "rebuild_embeddings_action"]

    def chunk_count_display(self, obj):
        return obj.chunks.count()

    chunk_count_display.short_description = "チャンク数"

    @admin.action(description="選択したソースのチャンクを再構築")
    def rebuild_chunks_action(self, request, queryset):
        n = 0
        for source in queryset:
            rebuild_chunks_for_knowledge_source(source)
            n += 1
        self.message_user(request, f"{n} 件のナレッジソースでチャンクを再構築しました。", messages.SUCCESS)

    @admin.action(description="選択したソースの chunk embedding を再生成")
    def rebuild_embeddings_action(self, request, queryset):
        total = 0
        for source in queryset:
            total += rebuild_embeddings_for_source(source)
        self.message_user(request, f"{total} 件の chunk の embedding を再生成しました。", messages.SUCCESS)


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    list_display = ["id", "knowledge_source", "chunk_index", "char_count", "has_embedding_display", "is_active", "updated_at"]
    list_filter = ["is_active", "knowledge_source"]
    search_fields = ["content"]
    readonly_fields = ["char_count", "embedding_model", "embedding_updated_at", "created_at", "updated_at"]
    actions = ["rebuild_embeddings_chunk_action"]

    def has_embedding_display(self, obj):
        return bool(getattr(obj, "embedding", None))

    has_embedding_display.short_description = "embedding"
    has_embedding_display.boolean = True

    @admin.action(description="選択した chunk の embedding を再生成")
    def rebuild_embeddings_chunk_action(self, request, queryset):
        n = sum(1 for ch in queryset if rebuild_embedding_for_chunk(ch))
        self.message_user(request, f"{n} 件の chunk の embedding を再生成しました。", messages.SUCCESS)
