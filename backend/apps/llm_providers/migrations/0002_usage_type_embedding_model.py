# Generated for Phase 7.5: OpenAI embedding provider and usage_type

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("llm_providers", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="llmprovidersetting",
            name="usage_type",
            field=models.CharField(
                choices=[("chat", "Chat のみ"), ("embedding", "Embedding のみ"), ("both", "Chat と Embedding")],
                default="both",
                max_length=20,
                verbose_name="利用用途",
            ),
        ),
        migrations.AddField(
            model_name="llmprovidersetting",
            name="embedding_model",
            field=models.CharField(
                blank=True,
                help_text="OpenAI: text-embedding-3-small 等。Ollama: nomic-embed-text 等。",
                max_length=255,
                verbose_name="Embedding モデル",
            ),
        ),
    ]
