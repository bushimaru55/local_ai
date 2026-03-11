from rest_framework import serializers
from .models import KnowledgeChunk, KnowledgeSource


class KnowledgeChunkSummarySerializer(serializers.ModelSerializer):
    """chunk の簡易一覧用。"""

    class Meta:
        model = KnowledgeChunk
        fields = ["id", "chunk_index", "char_count", "is_active"]


class KnowledgeSourceSerializer(serializers.ModelSerializer):
    chunk_count = serializers.SerializerMethodField()
    chunks = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeSource
        fields = [
            "id", "title", "slug", "description", "content",
            "is_active", "chunk_count", "chunks",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_chunk_count(self, obj):
        try:
            return obj.chunks.count()
        except Exception:
            return 0

    def get_chunks(self, obj):
        """chunk の簡易一覧（id, chunk_index, char_count, is_active）。"""
        try:
            return KnowledgeChunkSummarySerializer(
                obj.chunks.order_by("chunk_index")[:50],
                many=True,
            ).data
        except Exception:
            return []
