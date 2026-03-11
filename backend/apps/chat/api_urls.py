from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register(r"rooms", api_views.RoomViewSet, basename="room")
router.register(r"messages", api_views.MessageViewSet, basename="message")

urlpatterns = [
    path("", include(router.urls)),
]
