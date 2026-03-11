import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ai_apps", "0002_provider_setting_default_model"),
    ]

    operations = [
        migrations.CreateModel(
            name="AppPromptProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("identity_prompt", models.TextField(blank=True, verbose_name="アイデンティティ（このAIは何者か）")),
                ("behavior_prompt", models.TextField(blank=True, verbose_name="振る舞い（どう振る舞うか）")),
                ("tool_policy_prompt", models.TextField(blank=True, verbose_name="ツール方針（外部連携の扱い）")),
                ("memory_policy_prompt", models.TextField(blank=True, verbose_name="記憶方針（会話履歴・記憶の扱い）")),
                ("safety_prompt", models.TextField(blank=True, verbose_name="安全制約（禁止事項・回答ルール）")),
                ("default_system_prompt", models.TextField(blank=True, verbose_name="その他（補完用自由記述）")),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("version", models.CharField(blank=True, max_length=32, verbose_name="バージョン")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("app_definition", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="prompt_profile", to="ai_apps.appdefinition")),
            ],
            options={
                "ordering": ["-updated_at"],
                "verbose_name": "アプリプロンプトプロフィール",
                "verbose_name_plural": "アプリプロンプトプロフィール",
            },
        ),
    ]
