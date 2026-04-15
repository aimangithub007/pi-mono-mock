"""
papernode_client/client.py
PaperNodeClient — standard library untuk komunikasi agent ↔ platform.
REQ-7, REQ-15
"""
import hashlib
import hmac as _hmac
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# Import without relative imports for standalone usage
try:
    from exceptions import PaperNodeAuthError, PaperNodeConnectionError, PaperNodeAPIError
except ImportError:
    # Fallback for package usage
    from .exceptions import PaperNodeAuthError, PaperNodeConnectionError, PaperNodeAPIError

logger = logging.getLogger(__name__)

# REQ-15: exponential backoff delays
_RETRY_DELAYS = [1, 2, 4]


class PaperNodeClient:
    """
    Standard Python client untuk agent berkomunikasi dengan Agentic platform.

    Usage:
        client = PaperNodeClient()          # reads config.json from cwd
        tasks  = client.poll_tasks()
        for t in tasks:
            client.start_task(t["task_id"])
            # ... do work ...
            client.update_progress(t["task_id"], 50, "halfway there")
            client.complete_task(t["task_id"], result_data={"output": "done"})
        client.send_heartbeat("idle")
    """

    # ── init ──────────────────────────────────────────────────────────────────

    def __init__(self, config_path: str = "config.json"):
        """
        REQ-7 §9: Read config from config.json (agent_id, platform_url, secret_key).
        """
        cfg = self._load_config(config_path)
        self.agent_id    : str = cfg["agent_id"]
        self.platform_url: str = cfg["platform_url"].rstrip("/")
        self._secret_key : str = cfg["secret_key"]
        self._session = None  # lazy requests.Session

    # ── public API ────────────────────────────────────────────────────────────

    def poll_tasks(self, limit: int = 10, cursor: str = None) -> List[Dict]:
        """
        REQ-7 §2: Return list of task dicts.
        REQ-19: support limit + cursor.
        """
        params: Dict = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        resp = self._request("GET", f"/agent/{self.agent_id}/tasks", params=params)
        return resp.get("tasks", [])

    def start_task(self, task_id: str) -> Dict:
        """REQ-7 §3"""
        return self._request("POST", f"/agent/{self.agent_id}/tasks/{task_id}/start")

    def update_progress(self, task_id: str, percent: int,
                        message: str = "") -> Dict:
        """REQ-7 §4"""
        return self._request(
            "POST",
            f"/agent/{self.agent_id}/tasks/{task_id}/progress",
            body={"progress_percent": percent, "message": message},
        )

    def complete_task(self, task_id: str,
                      result_data: Any = None) -> Dict:
        """REQ-7 §5"""
        body: Dict = {}
        if result_data is not None:
            body["result_data"] = result_data
        return self._request(
            "POST",
            f"/agent/{self.agent_id}/tasks/{task_id}/complete",
            body=body,
        )

    def fail_task(self, task_id: str, error_message: str,
                  error_details: Any = None) -> Dict:
        """REQ-17 client-side"""
        body: Dict = {"error_message": error_message}
        if error_details is not None:
            body["error_details"] = error_details
        return self._request(
            "POST",
            f"/agent/{self.agent_id}/tasks/{task_id}/fail",
            body=body,
        )

    def send_heartbeat(self, status: str = "idle") -> Dict:
        """REQ-7 §6"""
        return self._request(
            "POST",
            f"/agent/{self.agent_id}/heartbeat",
            body={"status": status},
        )

    def refresh_config(self) -> Dict:
        """REQ-7 §6 / REQ-20 §6-7"""
        return self._request("GET", f"/agent/{self.agent_id}/config")

    # ── HMAC signing ──────────────────────────────────────────────────────────

    def _sign(self, body_bytes: bytes, timestamp: str) -> str:
        """
        REQ-7 §7-8, REQ-1 §8:
        HMAC-SHA256(secret_key, body_bytes.hex() + ":" + timestamp)
        """
        message = body_bytes.hex() + ":" + str(timestamp)
        return _hmac.new(
            self._secret_key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_headers(self, body_bytes: bytes) -> Dict[str, str]:
        """REQ-7 §8, REQ-1 §1-3"""
        timestamp = str(int(time.time()))
        sig       = self._sign(body_bytes, timestamp)
        return {
            "X-Agent-ID":   self.agent_id,
            "X-Signature":  sig,
            "X-Timestamp":  timestamp,
            "Content-Type": "application/json",
        }

    # ── HTTP with retry ───────────────────────────────────────────────────────

    def _get_session(self):
        if self._session is None:
            import requests
            self._session = requests.Session()
        return self._session

    def _request(self, method: str, path: str,
                 body: Optional[Dict] = None,
                 params: Optional[Dict] = None) -> Dict:
        """
        REQ-15: exponential backoff, max 3 attempts.
        Only retry on network errors + 5xx.
        Never retry 4xx.
        """
        url        = f"{self.platform_url}/api/paper{path}"
        body_bytes = json.dumps(body).encode("utf-8") if body else b""
        headers    = self._build_headers(body_bytes)

        last_exception = None
        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            if delay:
                logger.debug(f"Retry attempt {attempt} after {delay}s")
                time.sleep(delay)

            try:
                session = self._get_session()
                resp = session.request(
                    method    = method,
                    url       = url,
                    headers   = headers,
                    data      = body_bytes if body else None,
                    params    = params,
                    timeout   = 30,
                )

                # Auth errors — do NOT retry (REQ-15 §5)
                if resp.status_code in (401, 403):
                    raise PaperNodeAuthError(
                        resp.json().get("error", "Authentication failed"),
                        status_code=resp.status_code,
                    )

                # Conflict / bad request — do NOT retry (REQ-15 §5)
                if 400 <= resp.status_code < 500:
                    data = {}
                    try: data = resp.json()
                    except Exception: pass
                    raise PaperNodeAPIError(
                        data.get("error", f"Client error {resp.status_code}"),
                        status_code=resp.status_code,
                    )

                # Rate limit — do NOT retry immediately, respect Retry-After
                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 60))
                    raise PaperNodeAPIError(
                        f"Rate limited. Retry after {retry_after}s",
                        status_code=429,
                    )

                # 5xx — retry (REQ-15 §4)
                if resp.status_code >= 500:
                    last_exception = PaperNodeAPIError(
                        f"Server error {resp.status_code}",
                        status_code=resp.status_code,
                    )
                    continue

                # Success
                try:
                    return resp.json()
                except Exception:
                    return {"status": "ok"}

            except (PaperNodeAuthError, PaperNodeAPIError):
                raise
            except Exception as e:
                # Network error — retry (REQ-15 §4)
                last_exception = PaperNodeConnectionError(
                    f"Connection failed: {e}")
                logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                continue

        raise last_exception or PaperNodeConnectionError("Max retries exceeded")

    # ── config loader ─────────────────────────────────────────────────────────

    @staticmethod
    def _load_config(path: str) -> Dict:
        """REQ-7 §9: Load agent_id, platform_url, secret_key from config.json"""
        config_path = Path(path)
        if not config_path.exists():
            # Fallback to environment variables (useful for testing)
            agent_id     = os.environ.get("PAPER_AGENT_ID", "")
            platform_url = os.environ.get("PAPER_PLATFORM_URL", "http://localhost:5000")
            secret_key   = os.environ.get("PAPER_SECRET_KEY", "")
            if not agent_id:
                raise FileNotFoundError(
                    f"config.json not found at {path} and PAPER_AGENT_ID env not set")
            return {"agent_id": agent_id, "platform_url": platform_url, "secret_key": secret_key}

        with open(config_path, "r") as f:
            cfg = json.load(f)

        required = ["agent_id", "platform_url", "secret_key"]
        for key in required:
            if key not in cfg:
                raise KeyError(f"config.json missing required key: {key}")

        return cfg
