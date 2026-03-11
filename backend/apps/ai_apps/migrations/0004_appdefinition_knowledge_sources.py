from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("knowledge", "0001_initial"),
        ("ai_apps", "0003_apppromptprofile"),
    ]

    operations = [
        migrations.AddField(
            model_name="appdefinition",
            name="knowledge_sources",
            field=models.ManyToManyField(
                blank=True,
                related_name="app_definitions",
                to="knowledge.knowledgesource",
                verbose_name="ナレッジソース",
            ),
        ),
    ]
