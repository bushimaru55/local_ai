from apps.integrations.services.normalizers import (
    NormalizedIntegrationEvent,
    normalize_generic_webhook,
)


def test_normalize_generic_webhook_minimal():
    payload = {"text": "hello"}
    out = normalize_generic_webhook(1, payload)
    assert out is not None
    assert out.integration_id == 1
    assert out.text == "hello"
    assert out.event_type == "message"
    assert out.external_user_id == ""
    assert out.external_room_id == ""


def test_normalize_generic_webhook_full():
    payload = {
        "event_type": "message",
        "event_id": "evt1",
        "user_id": "U1",
        "room_id": "R1",
        "thread_id": "T1",
        "text": "hi",
    }
    out = normalize_generic_webhook(2, payload)
    assert out is not None
    assert out.external_event_id == "evt1"
    assert out.external_user_id == "U1"
    assert out.external_room_id == "R1"
    assert out.external_thread_id == "T1"
    assert out.text == "hi"


def test_normalize_generic_webhook_invalid():
    assert normalize_generic_webhook(1, None) is None
    assert normalize_generic_webhook(1, "not a dict") is None
