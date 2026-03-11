"""
サンプル「シンプルチャットボット」を 1 件作成する。
Ollama 用の LLM プロバイダ設定が無ければ作成し、AIアプリ定義とプロンプトプロフィールを作成する。
既に slug="sample-simple-chatbot" のアプリが存在する場合はスキップする。

例:
  python manage.py create_sample_simple_chatbot
"""
from django.core.management.base import BaseCommand

from apps.ai_apps.models import AppDefinition, AppPromptProfile
from apps.llm_providers.models import LLMProviderSetting


class Command(BaseCommand):
    help = "サンプル・シンプルチャットボット（Ollama 用）を 1 件作成する"

    def handle(self, *args, **options):
        slug = "sample-simple-chatbot"
        if AppDefinition.objects.filter(slug=slug).exists():
            self.stdout.write(
                self.style.WARNING(f"アプリ slug={slug} は既に存在します。スキップします。")
            )
            return

        provider = LLMProviderSetting.objects.filter(
            provider_type=LLMProviderSetting.ProviderType.OLLAMA,
        ).first()
        if not provider:
            provider = LLMProviderSetting.objects.create(
                name="Ollama ローカル",
                description="サンプル用。ローカル Ollama 接続。",
                provider_type=LLMProviderSetting.ProviderType.OLLAMA,
                usage_type=LLMProviderSetting.UsageType.CHAT,
                is_active=True,
                is_default=False,
                base_url="http://localhost:11434",
                default_model="llama3.2:3b",
            )
            self.stdout.write(
                self.style.SUCCESS(f"LLMプロバイダ設定を作成しました: id={provider.id}, name={provider.name}")
            )
        else:
            self.stdout.write(f"既存の Ollama プロバイダを使用します: id={provider.id}, name={provider.name}")

        app = AppDefinition.objects.create(
            name="サンプル・シンプルチャットボット",
            slug=slug,
            description="LLM との単純なチャット用サンプル。ナレッジなし。",
            is_active=True,
            provider_setting=provider,
            default_model="",
        )
        self.stdout.write(
            self.style.SUCCESS(f"AIアプリ定義を作成しました: id={app.id}, slug={app.slug}")
        )

        AppPromptProfile.objects.create(
            app_definition=app,
            identity_prompt="あなたは親切なアシスタントです。",
            behavior_prompt="簡潔に、わかりやすく答えてください。",
            safety_prompt="違法な内容や有害な内容の生成は拒否してください。",
            is_active=True,
            version="1.0",
        )
        self.stdout.write(
            self.style.SUCCESS("アプリプロンプトプロフィールを作成しました。")
        )

        self.stdout.write(
            self.style.SUCCESS(
                "完了。管理画面の「AIアプリ定義・設定」で「サンプル・シンプルチャットボット」を確認できます。"
            )
        )
