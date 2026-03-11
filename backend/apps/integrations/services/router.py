"""
受信イベントをどの AppDefinition に流すか解決する。
優先順: channel 一致 → keyword 一致 → integration の default app → 解決不能なら None。
"""
from apps.ai_apps.models import AppDefinition
from apps.integrations.models import Integration, IntegrationRoute


def resolve_app_for_event(
    integration: Integration,
    external_room_id: str,
    text: str,
) -> tuple[AppDefinition | None, str]:
    """
    正規化済みイベントに対して AppDefinition を解決する。
    戻り値: (app_definition or None, routing_reason: str)
    """
    routes = list(
        IntegrationRoute.objects.filter(
            integration=integration,
            is_active=True,
        ).select_related("app_definition").order_by("-priority", "id")
    )

    # 1. channel 一致（external_room_id が route_key と一致）
    if external_room_id:
        for r in routes:
            if r.route_type == IntegrationRoute.RouteType.CHANNEL and r.route_key == external_room_id:
                return r.app_definition, f"channel:{r.route_key}"

    # 2. keyword 一致（text に route_key が含まれる）
    if text:
        for r in routes:
            if r.route_type == IntegrationRoute.RouteType.KEYWORD and r.route_key and r.route_key in text:
                return r.app_definition, f"keyword:{r.route_key}"

    # 3. default route（route_type=default のルートの app_definition）
    for r in routes:
        if r.route_type == IntegrationRoute.RouteType.DEFAULT:
            return r.app_definition, "default_route"

    # 4. integration に紐づく default app_definition
    if integration.app_definition_id:
        return integration.app_definition, "integration_default"

    return None, "no_route"
