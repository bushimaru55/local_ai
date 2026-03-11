import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("chat", "0002_room_ai_app"),
        ("executions", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="execution",
            name="room",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="executions",
                to="chat.room",
            ),
        ),
        migrations.AddField(
            model_name="execution",
            name="input_excerpt",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="execution",
            name="output_excerpt",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="execution",
            name="completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
