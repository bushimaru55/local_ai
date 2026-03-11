from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register(r"", api_views.KnowledgeSourceViewSet, basename="knowledge-source")

urlpatterns = [
    path("", include(router.urls)),
]
