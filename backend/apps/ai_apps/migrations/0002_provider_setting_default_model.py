import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("llm_providers", "0001_initial"),
        ("ai_apps", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="appdefinition",
            name="provider_setting",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="app_definitions",
                to="llm_providers.llmprovidersetting",
            ),
        ),
        migrations.AddField(
            model_name="appdefinition",
            name="default_model",
            field=models.CharField(blank=True, max_length=255, verbose_name="デフォルトモデル"),
        ),
    ]
