import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agent.integrations.backend_client import BackendClient


class Handler(BaseHTTPRequestHandler):
    last = {}

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        Handler.last["path"] = self.path
        Handler.last["agent_id"] = self.headers.get("X-Deck-Agent-ID")
        Handler.last["body"] = json.loads(self.rfile.read(size)) if size else {}
        payload = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        return


class BackendClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_heartbeat_sends_credentials_and_payload(self):
        port = self.server.server_address[1]
        client = BackendClient(
            base_url=f"http://127.0.0.1:{port}",
            agent_id="agent-1",
            agent_token="secret",
        )
        result = client.heartbeat("https://127.0.0.1:8765/token/stream")
        self.assertTrue(result["ok"])
        self.assertEqual(Handler.last["path"], "/api/agent/heartbeat/")
        self.assertEqual(Handler.last["agent_id"], "agent-1")

    def test_external_backend_requires_https(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            BackendClient(base_url="http://backend.example.test")

    def test_agent_operations_are_opt_in_on_heartbeat(self):
        port = self.server.server_address[1]
        client = BackendClient(
            base_url=f"http://127.0.0.1:{port}",
            agent_id="agent-1",
            agent_token="secret",
        )
        client.heartbeat(include_operations=True)
        self.assertEqual(Handler.last["path"], "/api/agent/heartbeat/?include_operations=true")
