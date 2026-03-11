from django.db import models
from pgvector.django import VectorField


class KnowledgeSource(models.Model):
    """
    ナレッジ本文を保持する最小単位。
    手入力・貼り付け用。今回はファイルアップロードやベクトル検索は行わない。
    """
    title = models.CharField("タイトル", max_length=255)
    slug = models.SlugField("スラグ", max_length=100, unique=True)
    description = models.TextField("説明", blank=True)
    content = models.TextField("本文")
    is_active = models.BooleanField("有効", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "ナレッジソース"
        verbose_name_plural = "ナレッジソース"

    def __str__(self):
        return self.title


class KnowledgeChunk(models.Model):
    """
    KnowledgeSource を分割したチャンク。検索・注入は chunk 単位で行う。
    将来: embedding, token_count, metadata などを追加しやすい形。
    """
    knowledge_source = models.ForeignKey(
        KnowledgeSource,
        on_delete=models.CASCADE,
        related_name="chunks",
        verbose_name="ナレッジソース",
    )
    chunk_index = models.PositiveIntegerField("チャンク番号")
    content = models.TextField("本文")
    char_count = models.PositiveIntegerField("文字数", default=0)
    is_active = models.BooleanField("有効", default=True)
    # 意味検索用。null の場合はキーワード検索にフォールバック（フェーズ7）
    embedding = VectorField(dimensions=768, null=True, blank=True)
    embedding_model = models.CharField("embedding モデル", max_length=128, blank=True)
    embedding_updated_at = models.DateTimeField("embedding 更新日時", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["knowledge_source", "chunk_index"]
        verbose_name = "ナレッジチャンク"
        verbose_name_plural = "ナレッジチャンク"
        constraints = [
            models.UniqueConstraint(
                fields=["knowledge_source", "chunk_index"],
                name="knowledge_chunk_source_index_unique",
            )
        ]

    def __str__(self):
        return f"{self.knowledge_source.title} [#{self.chunk_index}]"
