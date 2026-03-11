"""
受信 payload を内部共通形式に正規化する。
チャネルごとの差分は adapter 差し替えで吸収。Slack / Google Chat 実装時はここに追加する。
"""
from dataclasses import dataclass
from typing import Any


@dataclass
class NormalizedIntegrationEvent:
    """内部共通イベント形式。"""
    integration_id: int
    event_type: str
    external_event_id: str
    external_user_id: str
    external_room_id: str
    external_thread_id: str
    text: str
    raw_payload: dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "integration_id": self.integration_id,
            "event_type": self.event_type,
            "external_event_id": self.external_event_id,
            "external_user_id": self.external_user_id,
            "external_room_id": self.external_room_id,
            "external_thread_id": self.external_thread_id,
            "text": self.text,
            "raw_payload": self.raw_payload,
        }


def normalize_generic_webhook(
    integration_id: int,
    payload: dict[str, Any],
) -> NormalizedIntegrationEvent | None:
    """
    汎用 webhook 用の正規化。
    payload に以下のキーがあれば使用。なければデフォルト／空で構築。
    期待キー: event_type, event_id, user_id, room_id, thread_id, text, message
    """
    if not isinstance(payload, dict):
        return None
    event_type = str(payload.get("event_type") or payload.get("type") or "message").strip() or "message"
    external_event_id = str(payload.get("event_id") or payload.get("id") or "").strip()
    external_user_id = str(payload.get("user_id") or payload.get("user") or "").strip()
    external_room_id = str(payload.get("room_id") or payload.get("channel_id") or payload.get("channel") or "").strip()
    external_thread_id = str(payload.get("thread_id") or payload.get("thread_ts") or "").strip()
    text = str(payload.get("text") or payload.get("message") or payload.get("content") or "").strip()
    if not text and isinstance(payload.get("message"), dict):
        text = str(payload["message"].get("text") or payload["message"].get("content") or "").strip()

    return NormalizedIntegrationEvent(
        integration_id=integration_id,
        event_type=event_type,
        external_event_id=external_event_id,
        external_user_id=external_user_id,
        external_room_id=external_room_id,
        external_thread_id=external_thread_id,
        text=text,
        raw_payload=payload,
    )
