from django.db import migrations
from pgvector.django import VectorExtension, VectorField


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0002_add_knowledge_chunk"),
    ]

    operations = [
        VectorExtension(),
        migrations.AddField(
            model_name="knowledgechunk",
            name="embedding",
            field=VectorField(dimensions=768, blank=True, null=True),
        ),
    ]
