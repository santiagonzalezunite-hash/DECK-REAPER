import hashlib
import importlib
import os
import ssl
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.apps import apps
from django.conf import settings
from django.test import Client, LiveServerTestCase, SimpleTestCase, override_settings
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.db import OperationalError, connection
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APIRequestFactory, APITestCase

from backend.apps.audit.models import AuditEvent
from backend.apps.authentication.models import ApiCredential
from backend.apps.devices.models import Device, DeviceCredential
from backend.apps.operations.models import OperationRequest
from backend.apps.sessions.models import RemoteSession
from backend.api.throttles import LoginThrottle
from backend.api.tokens import issue_api_token
from agent.integrations.backend_client import BackendClient


class ThrottleProxyTests(SimpleTestCase):
    def test_throttle_uses_the_client_address_after_one_trusted_proxy(self):
        request = APIRequestFactory().get(
            "/",
            HTTP_X_FORWARDED_FOR="198.51.100.23, 203.0.113.9",
            REMOTE_ADDR="127.0.0.1",
        )

        self.assertEqual(LoginThrottle().get_ident(request), "203.0.113.9")


class EnvironmentConfigurationTest(SimpleTestCase):
    def test_debug_disabled_without_environment_enforces_production_settings(self):
        manage_py = Path(__file__).resolve().parents[1] / "manage.py"
        environment = os.environ.copy()
        environment.pop("DJANGO_ENV", None)
        environment.update({
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "test-key-" + "x" * 64,
            "DJANGO_SECURE_COOKIES": "false",
            "DJANGO_SECURE_SSL_REDIRECT": "false",
            "DJANGO_SECURE_HSTS_SECONDS": "0",
            "DJANGO_ALLOWED_HOSTS": "localhost",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://localhost",
        })

        result = subprocess.run(
            [sys.executable, str(manage_py), "check"],
            cwd=manage_py.parent,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Production requires secure cookies and HTTPS redirection", result.stderr)


class HealthCheckTests(APITestCase):
    def test_health_check_confirms_database_connectivity(self):
        response = self.client.get("/healthz/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_check_returns_unavailable_when_database_is_down(self):
        with patch("backend.api.health.connection.cursor", side_effect=OperationalError("database down")):
            response = self.client.get("/healthz/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_health_check_is_reachable_by_internal_http_probe(self):
        response = self.client.get("/healthz/", secure=False)

        self.assertEqual(response.status_code, 200)


class DeckAPITestCase(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("demo", password="Seguro-2026!")
        self.api_token = issue_api_token(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.api_token}")

    def test_expired_session_closes_and_fails_pending_operations(self):
        device = Device.objects.create(owner=self.user, name="PC sesión antigua")
        started_at = timezone.now() - timedelta(
            seconds=settings.REMOTE_SESSION_MAX_AGE_SECONDS + 1,
        )
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
            started_at=started_at,
        )
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
        )

        response = self.client.get("/api/sessions/")

        self.assertEqual(response.status_code, 200)
        session.refresh_from_db()
        operation.refresh_from_db()
        self.assertEqual(session.status, RemoteSession.Status.EXPIRED)
        self.assertIsNotNone(session.ended_at)
        self.assertEqual(operation.status, OperationRequest.Status.FAILED)
        self.assertEqual(operation.result, {"error": "session_expired"})
        self.assertTrue(AuditEvent.objects.filter(event_type="session.expired").exists())

    def test_legacy_token_migration_hashes_storage_without_invalidating_token(self):
        user = get_user_model().objects.create_user("legacy-token", password="Seguro-2026!")
        legacy = Token.objects.create(user=user)

        migration = importlib.import_module(
            "backend.apps.authentication.migrations.0001_initial",
        )
        migration.hash_legacy_tokens(apps, SimpleNamespace(connection=connection))

        self.assertFalse(Token.objects.filter(user=user).exists())
        credential = ApiCredential.objects.get(user=user)
        self.assertEqual(
            credential.token_hash,
            hashlib.sha256(legacy.key.encode()).hexdigest(),
        )
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {legacy.key}")
        response = client.get("/api/devices/")
        self.assertEqual(response.status_code, 200)

    def test_user_can_create_owned_device(self):
        response = self.client.post("/api/devices/", {"name": "PC hackathon", "platform": "linux"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIn("agent_token", response.data)
        self.assertIn("agent_id", response.data)
        self.assertTrue(Device.objects.filter(owner=self.user, name="PC hackathon").exists())

    def test_owner_can_rotate_and_revoke_agent_credentials(self):
        device = Device.objects.create(owner=self.user, name="PC con credencial")
        previous_token = "previous-agent-token"
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-credential-lifecycle",
            token_hash=hashlib.sha256(previous_token.encode()).hexdigest(),
        )
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
        )

        other_user = get_user_model().objects.create_user("credential-outsider", password="Seguro-2026!")
        other_token = issue_api_token(other_user)
        other_client = APIClient()
        other_client.credentials(HTTP_AUTHORIZATION=f"Token {other_token}")
        denied = other_client.post(f"/api/devices/{device.pk}/credentials/rotate/", {}, format="json")
        self.assertEqual(denied.status_code, 404)

        rotated = self.client.post(f"/api/devices/{device.pk}/credentials/rotate/", {}, format="json")
        self.assertEqual(rotated.status_code, 200)
        self.assertEqual(rotated["Cache-Control"], "no-store")
        self.assertEqual(rotated.data["agent_id"], credential.agent_id)
        self.assertNotEqual(rotated.data["agent_token"], previous_token)
        credential.refresh_from_db()
        self.assertEqual(
            credential.token_hash,
            hashlib.sha256(rotated.data["agent_token"].encode()).hexdigest(),
        )
        self.assertTrue(credential.active)
        self.assertIsNone(credential.revoked_at)
        session.refresh_from_db()
        operation.refresh_from_db()
        self.assertEqual(session.status, RemoteSession.Status.CLOSED)
        self.assertEqual(operation.status, OperationRequest.Status.FAILED)
        self.assertEqual(operation.result, {"error": "agent_credential_changed"})
        device.refresh_from_db()
        self.assertEqual(device.status, "offline")
        self.assertEqual(device.mjpeg_url, "")

        rejected_old_token = self.client.post(
            "/api/agent/heartbeat/",
            {},
            format="json",
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN=previous_token,
        )
        self.assertEqual(rejected_old_token.status_code, 401)
        accepted_new_token = self.client.post(
            "/api/agent/heartbeat/",
            {},
            format="json",
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN=rotated.data["agent_token"],
        )
        self.assertEqual(accepted_new_token.status_code, 200)

        revoked = self.client.post(f"/api/devices/{device.pk}/credentials/revoke/", {}, format="json")
        self.assertEqual(revoked.status_code, 204)
        credential.refresh_from_db()
        self.assertFalse(credential.active)
        self.assertIsNotNone(credential.revoked_at)
        rejected = self.client.post(
            "/api/agent/heartbeat/",
            {},
            format="json",
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN=rotated.data["agent_token"],
        )
        self.assertEqual(rejected.status_code, 401)

    def test_login_throttle_limits_repeated_anonymous_attempts(self):
        cache.clear()
        self.addCleanup(cache.clear)
        client = APIClient()
        payload = {"username": "missing-user", "password": "invalid"}

        responses = [
            client.post("/api/auth/login/", payload, format="json")
            for _ in range(6)
        ]

        self.assertEqual([response.status_code for response in responses[:5]], [401] * 5)
        self.assertEqual(responses[5].status_code, 429)

    def test_registration_throttle_limits_account_creation(self):
        cache.clear()
        self.addCleanup(cache.clear)
        client = APIClient()
        payload = {"username": "rate-limited-user", "password": "Unrelated-Password-2026!"}

        responses = [
            client.post("/api/auth/register/", payload, format="json")
            for _ in range(4)
        ]

        self.assertEqual(responses[0].status_code, 200)
        self.assertEqual(responses[0]["Cache-Control"], "no-store")
        credential = ApiCredential.objects.get(user__username="rate-limited-user")
        self.assertEqual(
            credential.token_hash,
            hashlib.sha256(responses[0].data["token"].encode()).hexdigest(),
        )
        self.assertNotEqual(credential.token_hash, responses[0].data["token"])
        self.assertEqual([response.status_code for response in responses[1:3]], [409, 409])
        self.assertEqual(responses[3].status_code, 429)

    def test_api_token_login_is_throttled_and_not_cacheable(self):
        cache.clear()
        self.addCleanup(cache.clear)
        client = APIClient()
        valid = client.post(
            "/api/auth/token/",
            {"username": self.user.username, "password": "Seguro-2026!"},
            format="json",
        )
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid["Cache-Control"], "no-store")
        credential = ApiCredential.objects.get(user=self.user)
        self.assertEqual(
            credential.token_hash,
            hashlib.sha256(valid.data["token"].encode()).hexdigest(),
        )

        cache.clear()
        invalid_responses = [
            client.post(
                "/api/auth/token/",
                {"username": "missing-user", "password": "invalid"},
                format="json",
            )
            for _ in range(6)
        ]
        self.assertEqual(invalid_responses[0]["Cache-Control"], "no-store")
        self.assertEqual(invalid_responses[-1].status_code, 429)
        self.assertEqual(invalid_responses[-1]["Cache-Control"], "no-store")

    def test_user_cannot_create_session_for_foreign_device(self):
        other = get_user_model().objects.create_user("otro", password="Seguro-2026!")
        device = Device.objects.create(owner=other, name="PC ajeno")
        response = self.client.post("/api/sessions/", {"device": device.pk}, format="json")
        self.assertIn(response.status_code, (400, 403))

    def test_user_cannot_reassign_session_to_foreign_device(self):
        other = get_user_model().objects.create_user("otro-owner", password="Seguro-2026!")
        owned_device = Device.objects.create(owner=self.user, name="PC propio")
        foreign_device = Device.objects.create(owner=other, name="PC ajeno")
        session = RemoteSession.objects.create(
            user=self.user,
            device=owned_device,
            status=RemoteSession.Status.ACTIVE,
        )

        response = self.client.patch(
            f"/api/sessions/{session.pk}/",
            {"device": foreign_device.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        session.refresh_from_db()
        self.assertEqual(session.device_id, owned_device.pk)

    def test_device_stream_url_is_only_returned_during_an_active_session(self):
        device = Device.objects.create(
            owner=self.user,
            name="PC con stream",
            mjpeg_url="https://reaper.example.ts.net:8443/secret/stream",
            control_url="https://reaper.example.ts.net:10000/secret/",
            status="online",
            last_seen_at=timezone.now(),
        )

        response = self.client.get("/api/devices/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["mjpeg_url"], "")
        self.assertNotIn("control_url", response.data[0])

        RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        response = self.client.get("/api/devices/")

        self.assertEqual(response.data[0]["mjpeg_url"], f"/api/devices/{device.pk}/stream/")
        self.assertNotIn("secret", response.data[0]["mjpeg_url"])
        self.assertNotIn("control_url", response.data[0])

    @patch("backend.api.mjpeg_proxy.http.client.HTTPSConnection")
    def test_device_stream_proxy_requires_owner_session_and_streams_mjpeg(self, https_connection):
        device = Device.objects.create(
            owner=self.user,
            name="PC con stream",
            status="online",
            last_seen_at=timezone.now(),
            mjpeg_url="https://127.0.0.1:8765/ABCDEFGHIJKLMNOPQRSTUVWX/stream",
        )
        RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
            started_at=timezone.now(),
        )
        connection = Mock()
        upstream = Mock()
        upstream.status = 200
        upstream.headers = {"Content-Type": "multipart/x-mixed-replace; boundary=deckframe"}
        upstream.read1.side_effect = [
            b"--deckframe\r\n",
            b"Content-Type: image/jpeg\r\nContent-Length: 4\r\n\r\n",
            b"\xff\xd8\xff\xd9\r\n",
            b"",
        ]
        connection.getresponse.return_value = upstream
        https_connection.return_value = connection

        response = self.client.get(
            f"/api/devices/{device.pk}/stream/",
            HTTP_ACCEPT="multipart/x-mixed-replace, image/*",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "multipart/x-mixed-replace; boundary=deckframe")
        self.assertEqual(response["Cache-Control"], "no-store, no-cache, must-revalidate")
        self.assertEqual(
            list(response.streaming_content),
            [
                b"--deckframe\r\n",
                b"Content-Type: image/jpeg\r\nContent-Length: 4\r\n\r\n",
                b"\xff\xd8\xff\xd9\r\n",
            ],
        )
        upstream.close.assert_called_once()
        connection.request.assert_called_once_with(
            "GET",
            "/ABCDEFGHIJKLMNOPQRSTUVWX/stream",
            headers={"Accept": "multipart/x-mixed-replace"},
        )
        connection.connect.assert_called_once_with()
        connection.sock.settimeout.assert_called_once_with(None)
        https_connection.assert_called_once()
        self.assertEqual(https_connection.call_args.kwargs["timeout"], 8)
        self.assertEqual(
            https_connection.call_args.kwargs["context"].verify_mode,
            ssl.CERT_REQUIRED,
        )
        connection.close.assert_called_once()

    def test_device_stream_proxy_rejects_missing_or_foreign_session(self):
        device = Device.objects.create(
            owner=self.user,
            name="PC sin sesión",
            status="online",
            last_seen_at=timezone.now(),
            mjpeg_url="https://reaper.example.ts.net:8443/ABCDEFGHIJKLMNOPQRSTUVWX/stream",
        )
        response = self.client.get(f"/api/devices/{device.pk}/stream/")
        self.assertEqual(response.status_code, 404)

        other = get_user_model().objects.create_user("stream-other", password="Seguro-2026!")
        foreign_client = APIClient()
        foreign_client.force_authenticate(user=other)
        response = foreign_client.get(f"/api/devices/{device.pk}/stream/")
        self.assertEqual(response.status_code, 404)

    @patch("backend.api.mjpeg_proxy.http.client.HTTPSConnection")
    def test_device_stream_proxy_rejects_untrusted_upstream_host(self, https_connection):
        device = Device.objects.create(
            owner=self.user,
            name="PC con origen inválido",
            status="online",
            last_seen_at=timezone.now(),
            mjpeg_url="https://attacker.example:8765/ABCDEFGHIJKLMNOPQRSTUVWX/stream",
        )
        RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
            started_at=timezone.now(),
        )

        response = self.client.get(
            f"/api/devices/{device.pk}/stream/",
            HTTP_ACCEPT="multipart/x-mixed-replace, image/*",
        )

        self.assertEqual(response.status_code, 503)
        https_connection.assert_not_called()

    def test_operation_rejects_session_pointing_to_foreign_device(self):
        other = get_user_model().objects.create_user("foreign-device-owner", password="Seguro-2026!")
        foreign_device = Device.objects.create(owner=other, name="PC ajeno")
        session = RemoteSession.objects.create(
            user=self.user,
            device=foreign_device,
            status=RemoteSession.Status.ACTIVE,
        )

        response = self.client.post(
            "/api/operations/",
            {"session": session.pk, "action": "status", "payload": {}},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(OperationRequest.objects.filter(session=session).exists())

    def test_operation_requires_active_session(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        response = self.client.post(
            "/api/operations/",
            {"session": session.pk, "action": "text", "payload": {"text": "hola"}},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        operation = OperationRequest.objects.get(pk=response.data["id"])
        self.assertEqual(operation.device, device)

    def test_status_operation_is_accepted_for_active_session(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
            started_at=timezone.now(),
        )

        response = self.client.post(
            "/api/operations/",
            {"session": session.pk, "action": "status", "payload": {}},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["action"], "status")
        self.assertEqual(response.data["session"], session.pk)

    def test_operation_reports_closed_session_as_field_validation_error(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.CLOSED,
        )

        response = self.client.post(
            "/api/operations/",
            {"session": session.pk, "action": "status", "payload": {}},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("session", response.data)
        self.assertFalse(OperationRequest.objects.filter(session=session).exists())

    def test_session_creation_reuses_existing_active_session(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        existing = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
            started_at=timezone.now(),
        )

        response = self.client.post(
            "/api/sessions/",
            {"device": device.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], existing.pk)
        self.assertEqual(
            RemoteSession.objects.filter(
                user=self.user,
                device=device,
                status=RemoteSession.Status.ACTIVE,
            ).count(),
            1,
        )

    def test_agent_heartbeat_with_valid_credential(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-test",
            token_hash=hashlib.sha256(b"secret-test").hexdigest(),
        )
        self.client.credentials()
        response = self.client.post(
            "/api/agent/heartbeat/",
            {"mjpeg_url": "https://127.0.0.1:8765/token/stream"},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="secret-test",
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        device.refresh_from_db()
        self.assertEqual(device.status, "online")

    def test_empty_heartbeat_urls_do_not_clear_existing_stream_urls(self):
        device = Device.objects.create(
            owner=self.user,
            name="PC local",
            mjpeg_url="https://127.0.0.1:8765/ABCDEFGHIJKLMNOPQRSTUVWX/stream",
            control_url="https://127.0.0.1:8766/ABCDEFGHIJKLMNOPQRSTUVWX/",
        )
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-preserve-urls",
            token_hash=hashlib.sha256(b"preserve-secret").hexdigest(),
        )

        response = self.client.post(
            "/api/agent/heartbeat/",
            {"mjpeg_url": "", "control_url": ""},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="preserve-secret",
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        device.refresh_from_db()
        self.assertEqual(device.mjpeg_url, "https://127.0.0.1:8765/ABCDEFGHIJKLMNOPQRSTUVWX/stream")
        self.assertEqual(device.control_url, "https://127.0.0.1:8766/ABCDEFGHIJKLMNOPQRSTUVWX/")

    def test_agent_heartbeat_rejects_invalid_credential(self):
        self.client.credentials()
        response = self.client.post(
            "/api/agent/heartbeat/",
            {},
            HTTP_X_DECK_AGENT_ID="agent-invalid",
            HTTP_X_DECK_AGENT_TOKEN="invalid",
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_agent_heartbeat_rejects_non_https_urls(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-http",
            token_hash=hashlib.sha256(b"http-secret").hexdigest(),
        )
        self.client.credentials()
        response = self.client.post(
            "/api/agent/heartbeat/",
            {"control_url": "http://192.0.2.1:8766/token/"},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="http-secret",
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_device_presence_expires_after_missed_heartbeats(self):
        device = Device.objects.create(
            owner=self.user,
            name="PC sin heartbeat",
            status="online",
            last_seen_at=timezone.now() - timedelta(minutes=2),
        )
        response = self.client.get("/api/devices/")
        self.assertEqual(response.status_code, 200)
        item = next(item for item in response.data if item["id"] == device.pk)
        self.assertEqual(item["status"], "offline")

    def test_regular_heartbeat_does_not_claim_queued_operations(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-no-claim",
            token_hash=hashlib.sha256(b"no-claim-secret").hexdigest(),
        )
        session = RemoteSession.objects.create(user=self.user, device=device, status=RemoteSession.Status.ACTIVE)
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
        )
        self.client.credentials()
        response = self.client.post(
            "/api/agent/heartbeat/",
            {},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="no-claim-secret",
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["operations"], [])
        operation.refresh_from_db()
        self.assertEqual(operation.status, OperationRequest.Status.PENDING)

    def test_heartbeat_returns_pending_operations_for_agent(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-queue",
            token_hash=hashlib.sha256(b"queue-secret").hexdigest(),
        )
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
        )
        self.client.credentials()
        response = self.client.post(
            "/api/agent/heartbeat/?include_operations=true",
            {},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="queue-secret",
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["operations"]), 1)
        self.assertEqual(response.data["operations"][0]["action"], "status")
        operation.refresh_from_db()
        self.assertEqual(operation.status, OperationRequest.Status.RUNNING)

    def test_browser_login_uses_csrf_protected_session(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/login/")
        csrf = client.cookies["csrftoken"].value
        response = client.post(
            "/api/auth/login/",
            {"username": "demo", "password": "Seguro-2026!"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("_auth_user_id", client.session)
        self.assertEqual(client.get("/dashboard/").status_code, 200)

    def test_browser_login_rejects_missing_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/login/")
        response = client.post(
            "/api/auth/login/",
            {"username": "demo", "password": "Seguro-2026!"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_browser_dashboard_requires_session(self):
        response = Client().get("/dashboard/")
        self.assertEqual(response.status_code, 302)

    def test_browser_login_rejects_invalid_password(self):
        response = Client(enforce_csrf_checks=True)
        response.get("/login/")
        result = response.post(
            "/api/auth/login/",
            {"username": "demo", "password": "incorrecta"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=response.cookies["csrftoken"].value,
        )
        self.assertEqual(result.status_code, 401)

    def test_agent_can_complete_only_a_claimed_operation(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-result",
            token_hash=hashlib.sha256(b"result-secret").hexdigest(),
        )
        session = RemoteSession.objects.create(
            user=self.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
            status=OperationRequest.Status.RUNNING,
        )
        self.client.credentials()
        response = self.client.post(
            f"/api/agent/operations/{operation.pk}/",
            {"status": "succeeded", "result": {"executed": "status"}},
            HTTP_X_DECK_AGENT_ID=credential.agent_id,
            HTTP_X_DECK_AGENT_TOKEN="result-secret",
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        operation.refresh_from_db()
        self.assertEqual(operation.status, OperationRequest.Status.SUCCEEDED)
        self.assertTrue(AuditEvent.objects.filter(
            event_type="operation.succeeded",
            object_id=str(operation.pk),
        ).exists())

    def test_operation_payload_is_validated(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        session = RemoteSession.objects.create(user=self.user, device=device, status=RemoteSession.Status.ACTIVE)
        response = self.client.post(
            "/api/operations/",
            {"session": session.pk, "action": "move", "payload": {"dx": "bad", "dy": 1}},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_closing_session_cancels_pending_operations(self):
        device = Device.objects.create(owner=self.user, name="PC local")
        session = RemoteSession.objects.create(user=self.user, device=device, status=RemoteSession.Status.ACTIVE)
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=self.user,
            action="status",
            payload={},
        )
        response = self.client.delete(f"/api/sessions/{session.pk}/")
        self.assertEqual(response.status_code, 204)
        operation.refresh_from_db()
        self.assertEqual(operation.status, OperationRequest.Status.FAILED)
        self.assertEqual(operation.result, {"error": "session_closed"})


class AgentBackendLiveIntegrationTest(LiveServerTestCase):
    def test_authenticated_http_heartbeat_transitions_device_online(self):
        user = get_user_model().objects.create_user("agent-heartbeat-live", password="Seguro-2026!")
        device = Device.objects.create(owner=user, name="PC heartbeat", status="offline")
        raw_token = "live-heartbeat-secret"
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-heartbeat-live",
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        )
        client = BackendClient(
            base_url=self.live_server_url,
            agent_id=credential.agent_id,
            agent_token=raw_token,
        )

        response = client.heartbeat(
            mjpeg_url="https://127.0.0.1:8765/device/stream",
            control_url="https://127.0.0.1:8766/device/",
        )

        self.assertTrue(response["ok"])
        self.assertEqual(response["device_id"], device.pk)
        device.refresh_from_db()
        self.assertEqual(device.status, "online")
        self.assertIsNotNone(device.last_seen_at)
        api_client = APIClient()
        token = issue_api_token(user)
        api_client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        listed_device = api_client.get("/api/devices/").data[0]
        self.assertEqual(listed_device["status"], "online")

    def test_agent_claims_and_reports_operation_over_http(self):
        user = get_user_model().objects.create_user("agent-live", password="Seguro-2026!")
        device = Device.objects.create(owner=user, name="PC integración")
        raw_token = "live-integration-secret"
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id="agent-live-test",
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        )
        session = RemoteSession.objects.create(
            user=user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        operation = OperationRequest.objects.create(
            session=session,
            device=device,
            requested_by=user,
            action="status",
            payload={},
        )
        client = BackendClient(
            base_url=self.live_server_url,
            agent_id=credential.agent_id,
            agent_token=raw_token,
        )
        response = client.heartbeat(include_operations=True)
        self.assertEqual(response["operations"], [{
            "id": operation.pk,
            "action": "status",
            "payload": {},
        }])
        client.operation_result(operation.pk, "succeeded", {"system": "Linux"})
        operation.refresh_from_db()
        self.assertEqual(operation.status, OperationRequest.Status.SUCCEEDED)
        self.assertEqual(operation.result, {"system": "Linux"})
