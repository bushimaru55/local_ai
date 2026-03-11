"""
AIアプリの構造化プロンプトを system message 用文字列にレンダリングする。
将来: RAG方針・ツール利用可否・チャネル別差分などへ拡張。
"""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.ai_apps.models import AppPromptProfile

# セクションラベル（実行時に何の方針か分かるようにする）
SECTION_LABELS = {
    "identity_prompt": "[IDENTITY]",
    "behavior_prompt": "[BEHAVIOR]",
    "tool_policy_prompt": "[TOOLS]",
    "memory_policy_prompt": "[MEMORY]",
    "safety_prompt": "[SAFETY]",
    "default_system_prompt": "[DEFAULT]",
}

SECTION_ORDER = [
    "identity_prompt",
    "behavior_prompt",
    "tool_policy_prompt",
    "memory_policy_prompt",
    "safety_prompt",
    "default_system_prompt",
]


def render_system_prompt(profile: "AppPromptProfile") -> str:
    """
    AppPromptProfile の各セクションをラベル付きで連結し、1本の system prompt 文字列を返す。
    空の項目はスキップする。
    """
    if not profile or not getattr(profile, "is_active", True):
        return ""
    parts = []
    for key in SECTION_ORDER:
        label = SECTION_LABELS.get(key, f"[{key.upper()}]")
        content = (getattr(profile, key, None) or "").strip()
        if content:
            parts.append(f"{label}\n{content}")
    if not parts:
        return ""
    return "\n\n".join(parts)


def build_bootstrap_sections(app_definition) -> str:
    """
    AppDefinition に紐づく AppPromptProfile があれば render_system_prompt で組み立て、
    無ければ空文字を返す。
    """
    if not app_definition:
        return ""
    try:
        profile = getattr(app_definition, "prompt_profile", None)
        if profile is None:
            return ""
        return render_system_prompt(profile)
    except Exception:
        return ""
