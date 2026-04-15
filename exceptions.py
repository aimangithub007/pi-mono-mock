"""papernode_client/exceptions.py — REQ-7 §10-11"""


class PaperNodeAuthError(Exception):
    """Raised on 401/403 from platform."""
    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.status_code = status_code


class PaperNodeConnectionError(Exception):
    """Raised when platform is unreachable after max retries."""
    pass


class PaperNodeAPIError(Exception):
    """Raised on unexpected API errors (4xx except 401/403, or 5xx after retries)."""
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.status_code = status_code
