"""
ユーザー向けチャット GUI（エンドユーザーが操作する画面）。

- 既存 API・管理画面は変更しない。
- 認証は Django Session（ログインフォーム → login()）で、API は SessionAuthentication で利用。
"""
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def login_view(request):
    """
    GET /app/login/ - ログイン画面。
    POST /app/login/ - ログイン処理。成功時 /app/ へリダイレクト。
    """
    if request.user.is_authenticated:
        return redirect("user_app:index")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if not username or not password:
            return render(
                request,
                "user_app/login.html",
                {"error": "ユーザー名とパスワードを入力してください。"},
            )
        user = authenticate(request, username=username, password=password)
        if user is None:
            return render(
                request,
                "user_app/login.html",
                {"error": "ユーザー名またはパスワードが正しくありません。"},
            )
        login(request, user)
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect("user_app:index")
    return render(request, "user_app/login.html")


@require_http_methods(["GET"])
def logout_view(request):
    """GET /app/logout/ - ログアウトしてログイン画面へ。"""
    logout(request)
    return redirect("user_app:login")


@login_required(login_url="user_app:login")
@ensure_csrf_cookie
def app_index(request):
    """
    GET /app/ - ユーザー向けチャット GUI（SPA）。
    認証済みの場合のみ表示。未認証は /app/login/ へリダイレクト。
    """
    return render(request, "user_app/index.html")
