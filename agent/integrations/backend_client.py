"""HTTP client for controlled communication from the agent to Django."""

import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlparse


class BackendClient:
    def __init__(self, base_url=None, agent_id=None, agent_token=None, timeout=10):
        self.base_url = (base_url or os.getenv("DECK_BACKEND_URL", "http://127.0.0.1:8000")).rstrip("/")
        parsed_url = urlparse(self.base_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
            raise ValueError("DECK_BACKEND_URL debe ser una URL HTTP válida")
        if parsed_url.scheme != "https" and parsed_url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("El backend remoto debe usar HTTPS")
        self.agent_id = agent_id or os.getenv("DECK_AGENT_ID", "")
        self.agent_token = agent_token or os.getenv("DECK_AGENT_TOKEN", "")
        self.timeout = timeout

    def heartbeat(self, mjpeg_url="", control_url="", include_operations=False):
        suffix = "?include_operations=true" if include_operations else ""
        return self._request(
            "POST",
            f"/api/agent/heartbeat/{suffix}",
            {"mjpeg_url": mjpeg_url, "control_url": control_url},
        )

    def operation(self, operation_id):
        return self._request("GET", f"/api/agent/operations/{operation_id}/")

    def operation_result(self, operation_id, status, result):
        return self._request(
            "POST",
            f"/api/agent/operations/{operation_id}/",
            {"status": status, "result": result},
        )

    def _request(self, method, path, body=None):
        data = None
        headers = {
            "X-Deck-Agent-ID": self.agent_id,
            "X-Deck-Agent-Token": self.agent_token,
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = response.read()
                return json.loads(payload) if payload else {}
        except urllib.error.HTTPError as exc:
            payload = exc.read().decode("utf-8", "replace")
            raise RuntimeError(f"Backend HTTP {exc.code}: {payload}") from exc
