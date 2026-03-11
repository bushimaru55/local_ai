"""
受信イベントの一連処理: 正規化 → allowlist → routing → bridge。
event endpoint から呼び出す。
"""
import logging
from django.utils import timezone

from apps.integrations.models import Integration, IntegrationEventLog
from apps.integrations.services.normalizers import NormalizedIntegrationEvent, normalize_generic_webhook
from apps.integrations.services.allowlist import is_event_allowed
from apps.integrations.services.router import resolve_app_for_event
from apps.integrations.services.bridge import (
    dispatch_to_chat,
    upsert_external_identity,
)

logger = logging.getLogger(__name__)


def process_incoming_event(
    integration: Integration,
    payload: dict,
    normalizer=None,
) -> dict:
    """
    Webhook 受信から処理完了までの一連処理。
    normalizer: (integration_id, payload) -> NormalizedIntegrationEvent | None。未指定なら generic。
    戻り値: {
        "received": True,
        "ignored": bool,
        "processed": bool,
        "reason": str,
        "event_log_id": int | None,
        "room_id": int | None,
        "execution_id": int | None,
    }
    """
    result = {
        "received": True,
        "ignored": False,
        "processed": False,
        "reason": "",
        "event_log_id": None,
        "room_id": None,
        "execution_id": None,
    }

    if normalizer is None:
        normalizer = normalize_generic_webhook
    normalized = normalizer(integration.id, payload)
    if not normalized:
        result["ignored"] = True
        result["reason"] = "normalize_failed"
        return result

    event_log = IntegrationEventLog.objects.create(
        integration=integration,
        event_type=normalized.event_type,
        external_event_id=normalized.external_event_id,
        external_user_id=normalized.external_user_id,
        external_room_id=normalized.external_room_id,
        external_thread_id=normalized.external_thread_id,
        payload_json=normalized.raw_payload,
        normalized_text=normalized.text,
        status=IntegrationEventLog.EventStatus.RECEIVED,
    )
    result["event_log_id"] = event_log.id

    allowed, allow_reason = is_event_allowed(
        integration,
        normalized.external_user_id,
        normalized.external_room_id,
    )
    if not allowed:
        event_log.status = IntegrationEventLog.EventStatus.IGNORED
        event_log.error_message = allow_reason
        event_log.save(update_fields=["status", "error_message", "updated_at"])
        result["ignored"] = True
        result["reason"] = allow_reason
        return result

    if not normalized.text.strip():
        event_log.status = IntegrationEventLog.EventStatus.IGNORED
        event_log.error_message = "empty_text"
        event_log.save(update_fields=["status", "error_message", "updated_at"])
        result["ignored"] = True
        result["reason"] = "empty_text"
        return result

    app_definition, routing_reason = resolve_app_for_event(
        integration,
        normalized.external_room_id,
        normalized.text,
    )
    event_log.routing_reason = routing_reason
    event_log.status = IntegrationEventLog.EventStatus.ROUTED
    event_log.save(update_fields=["routing_reason", "status", "updated_at"])

    if not app_definition:
        result["ignored"] = True
        result["reason"] = "no_route"
        return result

    upsert_external_identity(
        integration=integration,
        external_user_id=normalized.external_user_id,
        external_room_id=normalized.external_room_id,
    )

    dispatch_result = dispatch_to_chat(
        integration=integration,
        app_definition=app_definition,
        external_room_id=normalized.external_room_id,
        external_user_id=normalized.external_user_id,
        external_thread_id=normalized.external_thread_id,
        text=normalized.text,
        event_log=event_log,
    )
    result["room_id"] = dispatch_result.get("room_id")
    result["execution_id"] = dispatch_result.get("execution_id")
    if dispatch_result.get("error"):
        result["reason"] = f"dispatch_error:{dispatch_result['error']}"
        return result
    result["processed"] = True
    result["reason"] = routing_reason
    return result
