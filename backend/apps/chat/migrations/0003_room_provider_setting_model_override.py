import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("llm_providers", "0001_initial"),
        ("chat", "0002_room_ai_app"),
    ]

    operations = [
        migrations.AddField(
            model_name="room",
            name="provider_setting",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="chat_rooms",
                to="llm_providers.llmprovidersetting",
            ),
        ),
        migrations.AddField(
            model_name="room",
            name="model_override",
            field=models.CharField(blank=True, max_length=255, verbose_name="モデル上書き"),
        ),
    ]
