"""
本番用設定。
使用する場合: 環境変数に DJANGO_SETTINGS_MODULE=config.settings.production を設定して起動する。
"""
from .base import *  # noqa: F401, F403

import environ

env = environ.Env()

# 本番では DEBUG を無効に。明示的に True にしない限り False。
DEBUG = env.bool("DEBUG", default=False)

# 本番では SECRET_KEY を環境変数で必須に近づける（空なら base の default になるが、本番では設定すること）
if not DEBUG and not env("SECRET_KEY", default=""):
    raise RuntimeError("本番では SECRET_KEY を環境変数に設定してください。")

# 本番では ALLOWED_HOSTS を明示設定すること推奨（空だと base の default）
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["*"])
if not DEBUG and set(ALLOWED_HOSTS) == {"*"}:
    # 本番で * のままは危険なので警告用。実際にブロックするかは運用判断。
    pass  # 必要なら raise RuntimeError("本番では ALLOWED_HOSTS を具体的に設定してください。")

# CORS: 本番では全許可をやめ、許可オリジンを列挙する
CORS_ALLOW_ALL_ORIGINS = env.bool("CORS_ALLOW_ALL_ORIGINS", default=False)
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[],
)

# 本番用セキュリティ関連（DEBUG が False のとき有効にしたい項目の例）
# リバースプロキシ背後で HTTPS を強制する場合は以下を有効にする
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# SECURE_SSL_REDIRECT = True
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# ログ: 本番では WARNING 以上を推奨
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": env("LOG_LEVEL", default="WARNING"),
    },
}
