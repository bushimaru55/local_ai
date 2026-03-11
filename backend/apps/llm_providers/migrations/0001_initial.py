from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="LLMProviderSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255, verbose_name="名前")),
                ("description", models.TextField(blank=True, verbose_name="説明")),
                ("provider_type", models.CharField(choices=[("ollama", "Ollama"), ("openai", "OpenAI"), ("vllm", "vLLM"), ("openai_compatible", "OpenAI Compatible")], max_length=32, verbose_name="プロバイダ種別")),
                ("is_active", models.BooleanField(default=True, verbose_name="有効")),
                ("is_default", models.BooleanField(default=False, verbose_name="デフォルトとして使用")),
                ("base_url", models.CharField(blank=True, max_length=500, verbose_name="Base URL")),
                ("api_key", models.CharField(blank=True, max_length=500, verbose_name="API Key")),
                ("default_model", models.CharField(blank=True, max_length=255, verbose_name="デフォルトモデル")),
                ("timeout_seconds", models.PositiveIntegerField(blank=True, default=120, null=True, verbose_name="タイムアウト(秒)")),
                ("temperature_default", models.FloatField(blank=True, null=True, verbose_name="デフォルト temperature")),
                ("extra_config", models.JSONField(blank=True, default=dict, verbose_name="追加設定")),
                ("last_tested_at", models.DateTimeField(blank=True, null=True, verbose_name="最終テスト日時")),
                ("last_test_status", models.CharField(blank=True, max_length=20, verbose_name="最終テスト結果")),
                ("last_test_message", models.TextField(blank=True, verbose_name="最終テストメッセージ")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-is_default", "-updated_at"],
                "verbose_name": "LLMプロバイダ設定",
                "verbose_name_plural": "LLMプロバイダ設定",
            },
        ),
    ]
