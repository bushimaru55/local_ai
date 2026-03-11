from django.urls import path
from . import api_views

urlpatterns = [
    path("<slug:slug>/events/", api_views.IntegrationEventsView.as_view(), name="integration-events"),
]
