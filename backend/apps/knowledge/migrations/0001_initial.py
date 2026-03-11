from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="KnowledgeSource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255, verbose_name="タイトル")),
                ("slug", models.SlugField(max_length=100, unique=True, verbose_name="スラグ")),
                ("description", models.TextField(blank=True, verbose_name="説明")),
                ("content", models.TextField(verbose_name="本文")),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-updated_at"],
                "verbose_name": "ナレッジソース",
                "verbose_name_plural": "ナレッジソース",
            },
        ),
    ]
