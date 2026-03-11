from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0003_pgvector_embedding"),
    ]

    operations = [
        migrations.AddField(
            model_name="knowledgechunk",
            name="embedding_model",
            field=models.CharField(blank=True, max_length=128, verbose_name="embedding モデル"),
        ),
        migrations.AddField(
            model_name="knowledgechunk",
            name="embedding_updated_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="embedding 更新日時"),
        ),
    ]
