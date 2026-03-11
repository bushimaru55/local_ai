"""
LLM プロバイダ設定の接続テストなど、サービス層。
API Key 等はここで扱い、将来暗号化へ差し替えやすいようにする。
"""
from django.utils import timezone

from core.llm import LLMError, LLMTimeoutError, get_llm_client_from_setting


def _run_chat_test(provider_setting) -> tuple[bool, str]:
    """Chat 疎通テスト。戻り値: (success, message)。"""
    try:
        client = get_llm_client_from_setting(provider_setting)
        client.generate_chat(messages=[{"role": "user", "content": "Hi"}], model=provider_setting.default_model or None)
        return True, "OK"
    except LLMTimeoutError as e:
        return False, f"Timeout: {e}"
    except LLMError as e:
        return False, str(e)
    except Exception as e:
        return False, str(e)


def _run_embedding_test(provider_setting) -> tuple[bool, str]:
    """Embedding 疎通テスト（usage_type が embedding/both のとき）。戻り値: (success, message)。"""
    from core.embeddings import get_embedding_provider_from_setting

    prov = get_embedding_provider_from_setting(provider_setting)
    if prov is None:
        return True, ""  # embedding 対象でなければスキップ
    result = prov.embed_text("test")
    if result and isinstance(result, list) and len(result) > 0:
        return True, "OK"
    return False, "Embedding returned empty or invalid"


def test_connection(provider_setting) -> dict:
    """
    指定設定で疎通確認する。
    usage_type に応じて Chat のみ / Embedding のみ / 両方 を実行し、
    実行したテストがすべて成功で success。成功/失敗を last_tested_at, last_test_status, last_test_message に保存。
    戻り値: {"success": bool, "message": str}
    """
    usage = (getattr(provider_setting, "usage_type", None) or "").lower()
    run_chat = usage in ("chat", "both")
    run_embedding = usage in ("embedding", "both") and (provider_setting.provider_type or "").lower() in ("openai", "openai_compatible", "ollama")

    messages = []
    all_ok = True

    if run_chat:
        chat_ok, chat_msg = _run_chat_test(provider_setting)
        if chat_ok:
            messages.append("Chat: OK")
        else:
            all_ok = False
            messages.append(f"Chat: {chat_msg}")

    if run_embedding:
        emb_ok, emb_msg = _run_embedding_test(provider_setting)
        if emb_ok:
            messages.append("Embedding: OK")
        else:
            all_ok = False
            messages.append(f"Embedding: {emb_msg}")

    if not run_chat and not run_embedding:
        final_message = "OK (no test run)"
    else:
        final_message = "; ".join(messages)

    provider_setting.last_tested_at = timezone.now()
    provider_setting.last_test_status = "success" if all_ok else "failed"
    provider_setting.last_test_message = final_message
    provider_setting.save(update_fields=["last_tested_at", "last_test_status", "last_test_message", "updated_at"])
    return {"success": all_ok, "message": final_message}
