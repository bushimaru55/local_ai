from django.urls import path, include

from . import api_views

urlpatterns = [
    path("health/", api_views.api_health),
    path("chat/test/", api_views.api_chat_test),
    path("auth/", include("apps.accounts.api_urls")),
    path("chat/", include("apps.chat.api_urls")),
    path("ai-apps/", include("apps.ai_apps.api_urls")),
    path("executions/", include("apps.executions.api_urls")),
    path("llm-providers/", include("apps.llm_providers.api_urls")),
    path("knowledge/", include("apps.knowledge.api_urls")),
    path("integrations/", include("apps.integrations.api_urls")),
]
