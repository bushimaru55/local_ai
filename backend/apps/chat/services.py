"""
チャット送信＋LLM 返答生成のサービス層。
provider / model の解決はここに閉じる。
"""
from django.conf import settings
from django.utils import timezone

from core.llm import LLMError, LLMTimeoutError, get_llm_client, get_llm_client_from_setting

from .models import Room, Message

# 会話履歴の最大件数（長さ制御用。None は無制限）
# TODO: トークン数ベースの切り詰めや、スライディングウィンドウを検討
MAX_MESSAGES_FOR_LLM = None


def resolve_provider_setting_for_room(room: Room):
    """
    Room → AppDefinition → DB default → env の順で有効な LLMProviderSetting を解決する。
    is_active=False の設定は使わない。無効なものしか無い場合は None（env フォールバック）。
    """
    from apps.llm_providers.models import LLMProviderSetting

    # 1. Room.provider_setting（有効な場合のみ）
    if getattr(room, "provider_setting_id", None):
        try:
            ps = room.provider_setting
            if ps and ps.is_active:
                return ps
        except Exception:
            pass

    # 2. Room.ai_app.provider_setting（有効な場合のみ）
    if getattr(room, "ai_app_id", None) and room.ai_app:
        try:
            ps = getattr(room.ai_app, "provider_setting", None)
            if ps and getattr(ps, "is_active", True):
                return ps
        except Exception:
            pass

    # 3. DB の is_default=True かつ is_active=True
    try:
        default_setting = LLMProviderSetting.objects.filter(is_active=True, is_default=True).first()
        if default_setting:
            return default_setting
    except Exception:
        pass

    # 4. env フォールバック（None を返し、呼び出し側で get_llm_client() が env を使う）
    return None


def resolve_model_for_room(room: Room, provider_setting=None) -> str:
    """
    使用するモデル名を解決する。
    優先順位: Room.model_override → AppDefinition.default_model → provider_setting.default_model → env。
    """
    # 1. Room.model_override
    override = (getattr(room, "model_override", None) or "").strip()
    if override:
        return override

    # 2. AppDefinition.default_model
    if getattr(room, "ai_app_id", None) and room.ai_app:
        app_model = (getattr(room.ai_app, "default_model", None) or "").strip()
        if app_model:
            return app_model

    # 3. provider_setting.default_model
    if provider_setting and getattr(provider_setting, "default_model", None):
        model = (provider_setting.default_model or "").strip()
        if model:
            return model

    # 4. env
    return getattr(settings, "OLLAMA_MODEL", "llama3.2:3b")


def get_llm_client_for_room(room: Room):
    """
    Room に応じた LLM クライアントを返す。
    resolve_provider_setting_for_room で設定を解決し、あればそれでクライアント構築、なければ get_llm_client()（env フォールバック）。
    """
    provider_setting = resolve_provider_setting_for_room(room)
    if provider_setting:
        return get_llm_client_from_setting(provider_setting)
    return get_llm_client()


def get_model_for_room(room: Room) -> str:
    """
    ルームで使用するモデル名を返す。
    解決順: Room.model_override → AppDefinition.default_model → provider_setting.default_model → env。
    """
    provider_setting = resolve_provider_setting_for_room(room)
    return resolve_model_for_room(room, provider_setting)


# Knowledge 注入の定数は apps.knowledge.services に集約（参照用）
from apps.knowledge.services import (
    MAX_KNOWLEDGE_CONTEXT_CHARS,
    MAX_KNOWLEDGE_SOURCES_CANDIDATES,
    extract_query_terms,
    get_active_chunks_for_sources,
    render_knowledge_context_from_chunks,
    render_knowledge_context_from_sources,
    search_relevant_chunks_hybrid,
    select_relevant_chunks_by_vector,
    select_relevant_knowledge_chunks,
    select_relevant_knowledge_sources,
)


def get_active_knowledge_sources_for_room(room: Room):
    """
    Room.ai_app に紐づく is_active かつ content が空でない KnowledgeSource を候補として取得する。
    件数は MAX_KNOWLEDGE_SOURCES_CANDIDATES まで（検索スコアで選ぶ前のプール）。
    """
    if not getattr(room, "ai_app_id", None) or not room.ai_app:
        return []
    try:
        qs = (
            room.ai_app.knowledge_sources.filter(is_active=True)
            .exclude(content="")
            .order_by("updated_at")[:MAX_KNOWLEDGE_SOURCES_CANDIDATES]
        )
        return list(qs)
    except Exception:
        return []


def get_query_text_from_room(room: Room) -> str:
    """
    ルームの直近 user 発話を結合した文字列を返す（embedding 用クエリ・キーワード抽出の元）。
    """
    try:
        user_messages = (
            room.messages.filter(role=Message.Role.USER)
            .order_by("-created_at")[:3]
        )
        texts = [m.content for m in user_messages if getattr(m, "content", None)]
        return " ".join(texts) if texts else ""
    except Exception:
        return ""


def extract_query_terms_from_room(room: Room) -> list[str]:
    """
    ルームの最新 user 発話を主なクエリに、直近数件の user 発話を補助的に結合して検索語を抽出する。
    """
    return extract_query_terms(get_query_text_from_room(room))


def render_knowledge_context(room: Room) -> tuple[str, str, str, list]:
    """
    ルームの ai_app に紐づくナレッジを chunk 単位で検索し、関連する chunk だけ [KNOWLEDGE] で連結する。
    フェーズ7.6: hybrid search を最優先。chunk が無い場合は source 単位フォールバック。
    戻り値: (context 文字列, search_mode, search_reason, selected_chunk_ids)。
    search_mode は "hybrid" | "vector" | "keyword" | "source" | "none"。
    """
    candidates = get_active_knowledge_sources_for_room(room)
    if not candidates:
        return "", "none", "no sources available", []

    query_terms = extract_query_terms_from_room(room)
    query_text = get_query_text_from_room(room)
    chunks = get_active_chunks_for_sources(candidates)

    if chunks:
        # 1. hybrid search（vector + keyword 統合、threshold 適用）
        ranked, search_mode, search_reason = search_relevant_chunks_hybrid(
            candidates, query_text, query_terms, chunks
        )
        if ranked:
            chunk_score_pairs = [(c["chunk"], c["final_score"]) for c in ranked]
            selected_ids = [getattr(c["chunk"], "id", None) for c in ranked]
            selected_ids = [i for i in selected_ids if i is not None]
            return (
                render_knowledge_context_from_chunks(
                    chunk_score_pairs, MAX_KNOWLEDGE_CONTEXT_CHARS
                ),
                search_mode,
                search_reason,
                selected_ids,
            )
        # hybrid でヒットなし
        return "", "none", search_reason, []

    # 2. chunk 未生成: source 単位フォールバック
    selected_with_scores = select_relevant_knowledge_sources(candidates, query_terms)
    if not selected_with_scores:
        return "", "none", "no source hit", []
    selected_sources = [s for s, _ in selected_with_scores]
    return (
        render_knowledge_context_from_sources(
            selected_sources, MAX_KNOWLEDGE_CONTEXT_CHARS
        ),
        "source",
        "source fallback (no chunks)",
        [],
    )


def build_system_prompt_for_room(room: Room) -> str:
    """
    Room に紐づく ai_app の AppPromptProfile から system prompt を組み立てる。
    Profile が無い・無効の場合は空文字（従来どおり system なしで動作）。
    """
    if not getattr(room, "ai_app_id", None) or not room.ai_app:
        return ""
    from apps.ai_apps.services.prompt_builder import build_bootstrap_sections
    return build_bootstrap_sections(room.ai_app)


def build_llm_messages(room: Room) -> tuple[list[dict[str, str]], dict]:
    """
    ルームの会話履歴を created_at 昇順で取得し、LLM 用 messages 配列を組み立てる。
    1. AppPromptProfile があればその内容を先頭に system message として追加する。
    2. 紐づく KnowledgeSource があれば、続けて knowledge context を system message として追加する。
    3. その後に user / assistant 履歴。role は user / assistant / system のみ。空 content は除外。
    戻り値: (messages, meta)。meta に knowledge_search_mode, knowledge_search_reason, selected_chunk_ids を含む。
    """
    messages = []
    system_content = build_system_prompt_for_room(room)
    if system_content:
        messages.append({"role": "system", "content": system_content})

    knowledge_content, search_mode, search_reason, selected_chunk_ids = render_knowledge_context(room)
    meta = {
        "knowledge_search_mode": search_mode,
        "knowledge_search_reason": search_reason,
        "selected_chunk_ids": selected_chunk_ids,
    }
    if knowledge_content:
        messages.append({"role": "system", "content": knowledge_content})

    qs = room.messages.all().order_by("created_at")
    if MAX_MESSAGES_FOR_LLM is not None:
        qs = qs[:MAX_MESSAGES_FOR_LLM]
    for m in qs:
        if m.role not in (Message.Role.USER, Message.Role.ASSISTANT, Message.Role.SYSTEM):
            continue
        content = (m.content or "").strip()
        if content == "":
            continue
        messages.append({"role": m.role, "content": content})
    return messages, meta


def _excerpt(text: str, max_len: int = 200) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def create_execution_log(room: Room, user, content: str, model_used: str, provider_setting=None):
    """実行開始時に Execution を1件作成。status=pending。provider_setting があれば保存。"""
    from apps.executions.models import Execution

    execution = Execution(
        user=user,
        app=room.ai_app,
        room=room,
        provider_setting=provider_setting,
        provider_type=getattr(provider_setting, "provider_type", "") if provider_setting else "",
        prompt=content,
        model_used=model_used,
        status=Execution.Status.PENDING,
        input_excerpt=_excerpt(content, 500),
    )
    execution.save()
    return execution


def finalize_execution_success(execution, result: dict, output_content: str = ""):
    """成功時に status / result / output_excerpt / completed_at を更新。"""
    from apps.executions.models import Execution

    execution.status = Execution.Status.SUCCESS
    execution.result = result
    execution.output_excerpt = _excerpt(output_content, 500)
    execution.error_message = ""
    execution.completed_at = timezone.now()
    execution.save(update_fields=["status", "result", "output_excerpt", "error_message", "completed_at", "updated_at"])


def finalize_execution_failure(execution, error_message: str):
    """失敗時に status / error_message / completed_at を更新。"""
    from apps.executions.models import Execution

    execution.status = Execution.Status.FAILED
    execution.error_message = error_message[:2000] if error_message else ""
    execution.completed_at = timezone.now()
    execution.save(update_fields=["status", "error_message", "completed_at", "updated_at"])


def send_message_and_generate_reply(room: Room, content: str, user):
    """
    1. role=user の Message を保存
    2. （任意）Room.title が "New chat" なら最初の user 発話から設定
    3. Execution を pending で作成
    4. 会話履歴を組み立てて LLM に問い合わせ
    5. 成功時: assistant Message 保存、Execution を success で完了
    6. 失敗時: assistant は作らず、Execution を failed で完了

    戻り値: dict
      - user_message: Message
      - assistant_message: Message or None
      - execution: Execution
    """
    content = (content or "").strip()
    if not content:
        raise ValueError("content is required")

    user_message = Message(room=room, role=Message.Role.USER, content=content)
    user_message.save()

    # 初回 user 発話で Room.title を自動設定（余力対応）
    if room.title == "New chat" or not (room.title or "").strip():
        room.title = _excerpt(content, 255) or "New chat"
        room.save(update_fields=["title", "updated_at"])

    provider_setting = resolve_provider_setting_for_room(room)
    model_used = resolve_model_for_room(room, provider_setting)
    execution = create_execution_log(room, user, content, model_used, provider_setting=provider_setting)

    try:
        messages, meta = build_llm_messages(room)
        client = get_llm_client_for_room(room)
        result = client.generate_chat(messages=messages, model=model_used)
        result = {**result, **meta}
    except LLMTimeoutError as e:
        finalize_execution_failure(execution, f"LLM timeout: {e}")
        return {"user_message": user_message, "assistant_message": None, "execution": execution}
    except LLMError as e:
        finalize_execution_failure(execution, f"LLM error: {e}")
        return {"user_message": user_message, "assistant_message": None, "execution": execution}

    reply_content = (result.get("content") or "").strip()
    assistant_message = Message(room=room, role=Message.Role.ASSISTANT, content=reply_content or "(empty reply)")
    assistant_message.save()

    finalize_execution_success(execution, result, reply_content)  # result に knowledge_search_mode 含む

    return {"user_message": user_message, "assistant_message": assistant_message, "execution": execution}
