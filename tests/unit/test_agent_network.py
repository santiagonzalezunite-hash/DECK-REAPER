import os
import unittest
from unittest.mock import patch

from agent.communication.network import (
    build_service_url,
    get_bind_address,
    is_allowed_browser_origin,
    redact_token,
)


class AgentBindAddressTests(unittest.TestCase):
    def test_defaults_to_loopback(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_bind_address(), "127.0.0.1")

    def test_accepts_private_ipv4(self):
        with patch.dict(os.environ, {"DECK_AGENT_BIND_ADDRESS": "192.168.1.42"}):
            self.assertEqual(get_bind_address(), "192.168.1.42")

    def test_rejects_wildcard_and_public_addresses(self):
        for value in ("0.0.0.0", "8.8.8.8", "::1"):
            with self.subTest(value=value), patch.dict(os.environ, {"DECK_AGENT_BIND_ADDRESS": value}):
                with self.assertRaises(ValueError):
                    get_bind_address()

    def test_builds_tailnet_service_urls(self):
        self.assertEqual(
            build_service_url(
                "https://reaper.example.ts.net:8443",
                "127.0.0.1",
                8765,
                "one-use-token",
                "/stream",
            ),
            "https://reaper.example.ts.net:8443/one-use-token/stream",
        )

    def test_redacts_bearer_token_from_http_log_message(self):
        message = 'GET /secret-bearer-token/stream?x=1 HTTP/1.1'

        redacted = redact_token(message, "secret-bearer-token")

        self.assertNotIn("secret-bearer-token", redacted)
        self.assertIn("[redacted]", redacted)

    def test_rejects_insecure_or_path_based_public_origins(self):
        for value in ("http://reaper.example.ts.net", "https://reaper.example.ts.net/prefix"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_service_url(value, "127.0.0.1", 8765, "token", "/stream")

    def test_browser_origin_must_match_configured_control_origin(self):
        self.assertTrue(is_allowed_browser_origin(
            "https://reaper.example.ts.net:10000",
            "127.0.0.1:8766",
            "https://reaper.example.ts.net:10000",
        ))
        self.assertFalse(is_allowed_browser_origin(
            "https://attacker.example",
            "127.0.0.1:8766",
            "https://reaper.example.ts.net:10000",
        ))

    def test_browser_origin_fallback_allows_only_matching_private_https_origin(self):
        self.assertTrue(is_allowed_browser_origin(
            "https://127.0.0.1:8766",
            "127.0.0.1:8766",
        ))
        self.assertFalse(is_allowed_browser_origin(
            "https://attacker.example",
            "attacker.example:8766",
        ))
        self.assertFalse(is_allowed_browser_origin(
            "",
            "127.0.0.1:8766",
        ))
