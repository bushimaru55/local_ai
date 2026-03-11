import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("llm_providers", "0001_initial"),
        ("executions", "0002_execution_room_completed_excerpts"),
    ]

    operations = [
        migrations.AddField(
            model_name="execution",
            name="provider_setting",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="executions",
                to="llm_providers.llmprovidersetting",
            ),
        ),
        migrations.AddField(
            model_name="execution",
            name="provider_type",
            field=models.CharField(blank=True, max_length=32, verbose_name="プロバイダ種別"),
        ),
    ]
