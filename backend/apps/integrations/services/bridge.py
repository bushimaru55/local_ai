"""
外部イベントを既存の Room / Message / Execution に橋渡しする。
既存の send_message_and_generate_reply を再利用する。
"""
import logging
from django.utils import timezone

from apps.chat.models import Room
from apps.chat.services import send_message_and_generate_reply
from apps.integrations.models import (
    Integration,
    IntegrationConversationBinding,
    IntegrationEventLog,
    ExternalIdentity,
)
from apps.ai_apps.models import AppDefinition

logger = logging.getLogger(__name__)


def get_integration_owner(integration: Integration):
    """Integration で使用する内部 User（Room.owner / Execution.user）。"""
    if getattr(integration, "internal_owner_id", None) and integration.internal_owner:
        return integration.internal_owner
    from django.contrib.auth import get_user_model
    User = get_user_model()
    fallback = User.objects.filter(is_active=True).order_by("id").first()
    if not fallback:
        raise ValueError("No user available for integration owner. Set Integration.internal_owner or create a user.")
    return fallback


def get_or_create_room_for_event(
    integration: Integration,
    app_definition: AppDefinition,
    external_room_id: str,
    external_user_id: str,
    external_thread_id: str,
) -> tuple[Room, IntegrationConversationBinding]:
    """
    外部 (integration, app, external_room_id, external_user_id, external_thread_id) に対応する
    内部 Room を取得または作成する。
    """
    external_thread_id = external_thread_id or ""
    external_user_id = external_user_id or ""

    binding = IntegrationConversationBinding.objects.filter(
        integration=integration,
        app_definition=app_definition,
        external_room_id=external_room_id,
        external_user_id=external_user_id,
        external_thread_id=external_thread_id,
    ).select_related("room").first()

    if binding:
        if not binding.is_active:
            binding.is_active = True
            binding.save(update_fields=["is_active", "updated_at"])
        return binding.room, binding

    owner = get_integration_owner(integration)
    room = Room.objects.create(
        owner=owner,
        ai_app=app_definition,
        title=f"Integration {integration.slug}",
    )
    binding = IntegrationConversationBinding.objects.create(
        integration=integration,
        app_definition=app_definition,
        external_room_id=external_room_id,
        external_user_id=external_user_id,
        external_thread_id=external_thread_id,
        room=room,
        is_active=True,
    )
    return room, binding


def upsert_external_identity(
    integration: Integration,
    external_user_id: str,
    external_room_id: str,
    external_user_name: str = "",
    external_room_name: str = "",
) -> ExternalIdentity | None:
    """外部 identity を記録し、last_seen_at を更新。既存は更新のみ。"""
    if not external_user_id and not external_room_id:
        return None
    u_id = external_user_id or ""
    r_id = external_room_id or ""
    identity = ExternalIdentity.objects.filter(
        integration=integration,
        external_user_id=u_id,
        external_room_id=r_id,
    ).first()
    if identity:
        ExternalIdentity.objects.filter(pk=identity.pk).update(last_seen_at=timezone.now())
        identity.refresh_from_db()
        return identity
    return ExternalIdentity.objects.create(
        integration=integration,
        external_user_id=u_id,
        external_room_id=r_id,
        external_user_name=external_user_name or "",
        external_room_name=external_room_name or "",
    )


def dispatch_to_chat(
    integration: Integration,
    app_definition: AppDefinition,
    external_room_id: str,
    external_user_id: str,
    external_thread_id: str,
    text: str,
    event_log: IntegrationEventLog,
) -> dict:
    """
    正規化済みテキストを既存チャット実行に橋渡しする。
    1. Room 取得または作成
    2. send_message_and_generate_reply 呼び出し
    3. event_log と binding を更新
    戻り値: {"room_id", "execution_id", "user_message_id", "assistant_message_id", "error"}
    """
    result = {"room_id": None, "execution_id": None, "user_message_id": None, "assistant_message_id": None, "error": None}

    try:
        room, binding = get_or_create_room_for_event(
            integration=integration,
            app_definition=app_definition,
            external_room_id=external_room_id,
            external_user_id=external_user_id,
            external_thread_id=external_thread_id or "",
        )
        result["room_id"] = room.id
        owner = get_integration_owner(integration)
        out = send_message_and_generate_reply(room, text, owner)
        result["user_message_id"] = getattr(out.get("user_message"), "id", None)
        result["assistant_message_id"] = getattr(out.get("assistant_message"), "id", None)
        result["execution_id"] = getattr(out.get("execution"), "id", None)

        binding.last_message_at = timezone.now()
        binding.save(update_fields=["last_message_at", "updated_at"])
        event_log.status = IntegrationEventLog.EventStatus.PROCESSED
        event_log.related_room_id = room.id
        event_log.related_execution_id = result["execution_id"]
        event_log.processed_at = timezone.now()
        event_log.save(update_fields=["status", "related_room_id", "related_execution_id", "processed_at", "updated_at"])
    except ValueError as e:
        result["error"] = str(e)
        event_log.status = IntegrationEventLog.EventStatus.FAILED
        event_log.error_message = str(e)
        event_log.processed_at = timezone.now()
        event_log.save(update_fields=["status", "error_message", "processed_at", "updated_at"])
        logger.warning("Integration dispatch ValueError: %s", e)
    except Exception as e:
        result["error"] = str(e)
        event_log.status = IntegrationEventLog.EventStatus.FAILED
        event_log.error_message = str(e)
        event_log.processed_at = timezone.now()
        event_log.save(update_fields=["status", "error_message", "processed_at", "updated_at"])
        logger.exception("Integration dispatch error: %s", e)
    return result
