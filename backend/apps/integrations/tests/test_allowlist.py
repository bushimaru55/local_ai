from django.test import TestCase
from django.contrib.auth import get_user_model

from apps.ai_apps.models import AppDefinition
from apps.integrations.models import Integration, ExternalIdentity
from apps.integrations.services.allowlist import is_event_allowed

User = get_user_model()


class AllowlistTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="testpass")
        self.app = AppDefinition.objects.create(name="Test App", slug="test-app", is_active=True)
        self.integration = Integration.objects.create(
            name="Test",
            slug="test-allowlist",
            integration_type=Integration.IntegrationType.WEBHOOK_GENERIC,
            is_active=True,
            allowlist_mode="allow_all",
            internal_owner=self.user,
        )

    def test_allow_all_mode(self):
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertTrue(allowed)
        self.assertEqual(reason, "allow_all")

    def test_integration_disabled(self):
        self.integration.is_active = False
        self.integration.save()
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertFalse(allowed)
        self.assertEqual(reason, "integration_disabled")

    def test_deny_all_mode(self):
        self.integration.allowlist_mode = "deny_all"
        self.integration.save()
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertFalse(allowed)
        self.assertEqual(reason, "deny_all")

    def test_identity_blocked(self):
        ExternalIdentity.objects.create(
            integration=self.integration,
            external_user_id="U1",
            external_room_id="R1",
            is_blocked=True,
        )
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertFalse(allowed)
        self.assertEqual(reason, "identity_blocked")

    def test_allowlist_mode_no_match(self):
        self.integration.allowlist_mode = "allowlist"
        self.integration.save()
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertFalse(allowed)
        self.assertEqual(reason, "allowlist_no_match")

    def test_allowlist_mode_match(self):
        self.integration.allowlist_mode = "allowlist"
        self.integration.save()
        ExternalIdentity.objects.create(
            integration=self.integration,
            external_user_id="U1",
            external_room_id="R1",
            is_allowed=True,
        )
        allowed, reason = is_event_allowed(self.integration, "U1", "R1")
        self.assertTrue(allowed)
        self.assertEqual(reason, "allowlist_match")
