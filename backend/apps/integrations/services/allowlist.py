"""
allowlist / block 制御。
integration 単位の有効無効、external_user_id / external_room_id 単位の許可・拒否を判定する。
"""
from django.db import models as django_models

from apps.integrations.models import Integration, ExternalIdentity


def is_event_allowed(
    integration: Integration,
    external_user_id: str,
    external_room_id: str,
) -> tuple[bool, str]:
    """
    イベントが許可されているか判定する。
    戻り値: (allowed: bool, reason: str)
    """
    if not integration.is_active:
        return False, "integration_disabled"

    mode = getattr(integration, "allowlist_mode", "allow_all") or "allow_all"

    if mode == "deny_all":
        return False, "deny_all"

    # ブロックチェック（全モードで適用）。user 単位・room 単位で "" はワイルドカード
    blocked = ExternalIdentity.objects.filter(
        integration=integration,
        is_blocked=True,
    )
    blocked = blocked.filter(
        django_models.Q(external_user_id="") | django_models.Q(external_user_id=external_user_id),
    )
    blocked = blocked.filter(
        django_models.Q(external_room_id="") | django_models.Q(external_room_id=external_room_id),
    )
    if blocked.exists():
        return False, "identity_blocked"

    if mode == "allow_all":
        return True, "allow_all"

    # allowlist モード: 明示的に許可された identity のみ（user 単位・room 単位の両方考慮）
    if mode == "allowlist":
        allowed = ExternalIdentity.objects.filter(
            integration=integration,
            is_allowed=True,
        )
        # identity の external_user_id が空なら「全ユーザ」、一致すればそのユーザ
        allowed = allowed.filter(
            django_models.Q(external_user_id="") | django_models.Q(external_user_id=external_user_id),
        )
        allowed = allowed.filter(
            django_models.Q(external_room_id="") | django_models.Q(external_room_id=external_room_id),
        )
        if allowed.exists():
            return True, "allowlist_match"
        return False, "allowlist_no_match"

    return True, "allow_all"
