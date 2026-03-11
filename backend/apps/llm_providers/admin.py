from django.contrib import admin
from django import forms
from .models import LLMProviderSetting


class LLMProviderSettingAdminForm(forms.ModelForm):
    """
    編集時は api_key を表示しない。空で保存すれば既存キーを維持。
    api_key_input はクラスで宣言し、fieldsets から参照できるようにする。
    """
    api_key_input = forms.CharField(
        label="API Key",
        required=False,
        widget=forms.PasswordInput(attrs={"placeholder": "空のまま保存すると既存のキーを維持", "autocomplete": "new-password"}),
        help_text="OpenAI 等で必要な場合のみ入力。一覧・詳細ではマスク表示されます。",
    )

    class Meta:
        model = LLMProviderSetting
        exclude = ["api_key"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 追加画面では readonly フィールドがフォームに含まれないため、存在する場合のみ disabled にする
        for key in ("last_tested_at", "last_test_status", "last_test_message"):
            if key in self.fields:
                self.fields[key].disabled = True
        if self.instance.pk:
            self.fields["api_key_input"].help_text = "変更する場合のみ入力。空のまま保存すると既存のキーを維持します。"

    def save(self, commit=True):
        obj = super().save(commit=False)
        new_key = self.cleaned_data.get("api_key_input", "").strip()
        if new_key:
            obj.api_key = new_key
        elif not obj.pk:
            obj.api_key = ""
        if commit:
            obj.save()
        return obj


def run_connection_test(modeladmin, request, queryset):
    from django.contrib import messages
    from .services import test_connection

    if not queryset.exists():
        modeladmin.message_user(request, "対象が選択されていません。", level=messages.WARNING)
        return

    success_count = 0
    fail_count = 0
    details = []
    for obj in queryset:
        result = test_connection(obj)
        if result["success"]:
            success_count += 1
            details.append(f"{obj.name}: 成功")
        else:
            fail_count += 1
            details.append(f"{obj.name}: 失敗 - {result['message']}")

    if fail_count == 0:
        modeladmin.message_user(
            request,
            f"接続テストを {queryset.count()} 件実行しました。すべて成功しました。",
            level=messages.SUCCESS,
        )
    else:
        modeladmin.message_user(
            request,
            f"接続テスト: 成功 {success_count} 件、失敗 {fail_count} 件。\n" + "\n".join(details),
            level=messages.ERROR,
        )


run_connection_test.short_description = "接続テストを実行"


@admin.register(LLMProviderSetting)
class LLMProviderSettingAdmin(admin.ModelAdmin):
    form = LLMProviderSettingAdminForm
    list_display = [
        "name", "provider_type", "usage_type", "is_active", "is_default",
        "default_model", "embedding_model", "api_key_masked", "last_test_status", "updated_at",
    ]
    list_filter = ["provider_type", "usage_type", "is_active", "is_default"]
    search_fields = ["name", "default_model", "embedding_model"]
    readonly_fields = ["last_tested_at", "last_test_status", "last_test_message", "created_at", "updated_at"]
    ordering = ["-is_default", "-updated_at"]
    actions = [run_connection_test]

    def get_fieldsets(self, request, obj=None):
        return [
            (None, {"fields": ["name", "description", "provider_type", "usage_type", "is_active", "is_default"]}),
            ("接続設定", {"fields": ["base_url", "api_key_input", "default_model", "embedding_model", "timeout_seconds", "temperature_default", "extra_config"]}),
            ("接続テスト結果", {"fields": ["last_tested_at", "last_test_status", "last_test_message"], "classes": ["collapse"]}),
            ("日時", {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
        ]

