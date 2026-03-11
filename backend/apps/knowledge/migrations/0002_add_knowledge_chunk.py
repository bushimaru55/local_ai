from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="KnowledgeChunk",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("chunk_index", models.PositiveIntegerField(verbose_name="チャンク番号")),
                ("content", models.TextField(verbose_name="本文")),
                ("char_count", models.PositiveIntegerField(default=0, verbose_name="文字数")),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "knowledge_source",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="chunks",
                        to="knowledge.knowledgesource",
                        verbose_name="ナレッジソース",
                    ),
                ),
            ],
            options={
                "verbose_name": "ナレッジチャンク",
                "verbose_name_plural": "ナレッジチャンク",
                "ordering": ["knowledge_source", "chunk_index"],
            },
        ),
        migrations.AddConstraint(
            model_name="knowledgechunk",
            constraint=models.UniqueConstraint(
                fields=("knowledge_source", "chunk_index"),
                name="knowledge_chunk_source_index_unique",
            ),
        ),
    ]
