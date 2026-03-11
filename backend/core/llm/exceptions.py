class LLMError(Exception):
    """LLM 呼び出しの基底例外。provider 由来のエラーをラップする。"""

    def __init__(self, message: str, status_code: int | None = None, cause: Exception | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.cause = cause


class LLMTimeoutError(LLMError):
    """LLM 呼び出しがタイムアウトした場合。"""
