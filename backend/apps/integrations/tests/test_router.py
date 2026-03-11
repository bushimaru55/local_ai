from django.test import TestCase
from django.contrib.auth import get_user_model

from apps.ai_apps.models import AppDefinition
from apps.integrations.models import Integration, IntegrationRoute
from apps.integrations.services.router import resolve_app_for_event

User = get_user_model()


class RouterTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="testpass")
        self.app_default = AppDefinition.objects.create(name="Default App", slug="default-app", is_active=True)
        self.app_channel = AppDefinition.objects.create(name="Channel App", slug="channel-app", is_active=True)
        self.app_keyword = AppDefinition.objects.create(name="Keyword App", slug="keyword-app", is_active=True)
        self.integration = Integration.objects.create(
            name="Test",
            slug="test-router",
            integration_type=Integration.IntegrationType.WEBHOOK_GENERIC,
            is_active=True,
            app_definition=self.app_default,
            internal_owner=self.user,
        )

    def test_integration_default(self):
        app, reason = resolve_app_for_event(self.integration, "", "hello")
        self.assertIsNotNone(app)
        self.assertEqual(app.slug, "default-app")
        self.assertEqual(reason, "integration_default")

    def test_channel_route_priority(self):
        IntegrationRoute.objects.create(
            integration=self.integration,
            route_type=IntegrationRoute.RouteType.CHANNEL,
            route_key="R123",
            app_definition=self.app_channel,
            priority=10,
            is_active=True,
        )
        app, reason = resolve_app_for_event(self.integration, "R123", "hello")
        self.assertIsNotNone(app)
        self.assertEqual(app.slug, "channel-app")
        self.assertEqual(reason, "channel:R123")

    def test_keyword_route(self):
        IntegrationRoute.objects.create(
            integration=self.integration,
            route_type=IntegrationRoute.RouteType.KEYWORD,
            route_key="助けて",
            app_definition=self.app_keyword,
            priority=5,
            is_active=True,
        )
        app, reason = resolve_app_for_event(self.integration, "", "誰か助けて")
        self.assertIsNotNone(app)
        self.assertEqual(app.slug, "keyword-app")
        self.assertEqual(reason, "keyword:助けて")

    def test_no_route(self):
        self.integration.app_definition = None
        self.integration.save()
        IntegrationRoute.objects.filter(integration=self.integration).delete()
        app, reason = resolve_app_for_event(self.integration, "", "hello")
        self.assertIsNone(app)
        self.assertEqual(reason, "no_route")
