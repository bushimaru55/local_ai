from django.urls import path

from . import views_user_app

app_name = "user_app"

urlpatterns = [
    path("login/", views_user_app.login_view, name="login"),
    path("logout/", views_user_app.logout_view, name="logout"),
    path("", views_user_app.app_index, name="index"),
]
