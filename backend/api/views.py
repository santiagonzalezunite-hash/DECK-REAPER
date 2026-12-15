import hashlib
import math
import secrets
from datetime import timedelta
import json
from urllib.parse import urlparse

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import StreamingHttpResponse
from django.utils import timezone
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from backend.apps.audit.models import AuditEvent
from backend.api.tokens import issue_api_token
from backend.apps.devices.models import Device, DeviceCredential
from backend.apps.operations.models import OperationRequest
from backend.apps.sessions.models import RemoteSession
from backend.api.throttles import LoginThrottle, RegistrationThrottle
from backend.api.session_lifecycle import expire_stale_sessions, session_expiration_cutoff
from backend.api.mjpeg_proxy import MjpegProxyError, iter_upstream_chunks, open_local_mjpeg_upstream
class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True)

    def validate_password(self, value):
        try:
            validate_password(value)
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [RegistrationThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        User = get_user_model()
        username = serializer.validated_data["username"].strip()
        if User.objects.filter(username=username).exists():
            return Response({"error": "El usuario ya existe"}, status=409)
        user = User.objects.create_user(username=username, password=serializer.validated_data["password"])
        token = issue_api_token(user)
        AuditEvent.objects.create(actor=user, event_type="user.registered", object_type="user", object_id=str(user.pk))
        response = Response({"token": token, "username": user.username})
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class SessionLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginThrottle]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({"error": "El cuerpo debe ser un objeto JSON"}, status=400)
        username = request.data.get("username")
        password = request.data.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return Response({"error": "Usuario y contraseña son requeridos"}, status=400)
        user = authenticate(request, username=username.strip(), password=password)
        if user is None:
            return Response({"error": "Credenciales inválidas"}, status=401)
        login(request, user)
        return Response({"username": user.get_username()})


class SessionTokenView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginThrottle]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({"error": "El cuerpo debe ser un objeto JSON"}, status=400)
        username = request.data.get("username")
        password = request.data.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return Response({"error": "Usuario y contraseña son requeridos"}, status=400)
        user = authenticate(request, username=username.strip(), password=password)
        if user is None:
            return Response(
                {"non_field_errors": ["No puede iniciar sesión con las credenciales proporcionadas."]},
                status=400,
            )
        response = Response({"token": issue_api_token(user)})
        response["Cache-Control"] = "no-store"
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class SessionLogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=204)


class CurrentUserView(APIView):
    def get(self, request):
        return Response({"username": request.user.get_username()})


class DeviceSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    mjpeg_url = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = ["id", "name", "platform", "status", "last_seen_at", "mjpeg_url", "created_at"]
        read_only_fields = ["status", "last_seen_at", "mjpeg_url", "created_at"]

    def get_status(self, device):
        if device.status == "online" and (
            device.last_seen_at is None or device.last_seen_at < timezone.now() - timedelta(seconds=45)
        ):
            return "offline"
        return device.status

    def get_mjpeg_url(self, device):
        if (
            not getattr(device, "has_active_session", False)
            or device.status != "online"
            or device.last_seen_at is None
            or device.last_seen_at < timezone.now() - timedelta(seconds=45)
            or not device.mjpeg_url
        ):
            return ""
        return f"/api/devices/{device.pk}/stream/"


class DeviceViewSet(viewsets.ModelViewSet):
    serializer_class = DeviceSerializer

    def get_queryset(self):
        expire_stale_sessions()
        active_sessions = RemoteSession.objects.filter(
            device_id=OuterRef("pk"),
            user=self.request.user,
            status=RemoteSession.Status.ACTIVE,
        ).filter(
            Q(started_at__isnull=True) | Q(started_at__gte=session_expiration_cutoff())
        )
        return (
            Device.objects.filter(owner=self.request.user)
            .annotate(has_active_session=Exists(active_sessions))
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        device = serializer.save(owner=self.request.user)
        raw_token = secrets.token_urlsafe(32)
        credential = DeviceCredential.objects.create(
            device=device,
            agent_id=f"agent-{device.pk}-{secrets.token_hex(6)}",
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        )
        self.agent_token = raw_token
        self.agent_id = credential.agent_id
        AuditEvent.objects.create(
            actor=self.request.user,
            event_type="device.registered",
            object_type="device",
            object_id=str(device.pk),
            metadata={"name": device.name},
        )

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        response.data["agent_token"] = getattr(self, "agent_token", "")
        response.data["agent_id"] = getattr(self, "agent_id", "")
        response["Cache-Control"] = "no-store"
        return response

    @action(detail=True, methods=["post"], url_path="credentials/rotate")
    def rotate_agent_credential(self, request, pk=None):
        device = self.get_object()
        raw_token = secrets.token_urlsafe(32)
        now = timezone.now()

        with transaction.atomic():
            credential = DeviceCredential.objects.select_for_update().get(device=device)
            credential.token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            credential.active = True
            credential.revoked_at = None
            credential.save(update_fields=["token_hash", "active", "revoked_at"])
            self._invalidate_agent_sessions(device, now)
            AuditEvent.objects.create(
                actor=request.user,
                event_type="device.credential_rotated",
                object_type="device",
                object_id=str(device.pk),
            )

        response = Response({"agent_id": credential.agent_id, "agent_token": raw_token})
        response["Cache-Control"] = "no-store"
        return response

    @action(detail=True, methods=["post"], url_path="credentials/revoke")
    def revoke_agent_credential(self, request, pk=None):
        device = self.get_object()
        now = timezone.now()

        with transaction.atomic():
            credential = DeviceCredential.objects.select_for_update().get(device=device)
            if credential.active:
                credential.active = False
                credential.revoked_at = now
                credential.save(update_fields=["active", "revoked_at"])
                self._invalidate_agent_sessions(device, now)
                AuditEvent.objects.create(
                    actor=request.user,
                    event_type="device.credential_revoked",
                    object_type="device",
                    object_id=str(device.pk),
                )

        return Response(status=204)

    @staticmethod
    def _invalidate_agent_sessions(device, now):
        active_sessions = RemoteSession.objects.select_for_update().filter(
            device=device,
            status=RemoteSession.Status.ACTIVE,
        )
        session_ids = list(active_sessions.values_list("id", flat=True))
        active_sessions.update(status=RemoteSession.Status.CLOSED, ended_at=now)
        if session_ids:
            OperationRequest.objects.filter(
                session_id__in=session_ids,
                status=OperationRequest.Status.PENDING,
            ).update(
                status=OperationRequest.Status.FAILED,
                result={"error": "agent_credential_changed"},
                completed_at=now,
            )
        device.status = "offline"
        device.mjpeg_url = ""
        device.control_url = ""
        device.save(update_fields=["status", "mjpeg_url", "control_url"])


class DeviceMjpegStreamView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [JSONRenderer]

    def perform_content_negotiation(self, request, force=False):
        # Errors are JSON; successful responses are StreamingHttpResponse MJPEG.
        renderer = self.get_renderers()[0]
        return renderer, renderer.media_type

    def get(self, request, device_id):
        expire_stale_sessions()
        device = Device.objects.filter(owner=request.user, pk=device_id).first()
        if device is None:
            return Response({"error": "Dispositivo no disponible"}, status=404)

        active_session = RemoteSession.objects.filter(
            user=request.user,
            device=device,
            status=RemoteSession.Status.ACTIVE,
        ).filter(
            Q(started_at__isnull=True)
            | Q(started_at__gte=session_expiration_cutoff())
        ).exists()
        if not active_session:
            return Response({"error": "Sesión remota no activa"}, status=404)
        if (
            device.status != "online"
            or device.last_seen_at is None
            or device.last_seen_at < timezone.now() - timedelta(seconds=45)
        ):
            return Response({"error": "El agente de vídeo no está disponible"}, status=503)

        try:
            upstream, content_type = open_local_mjpeg_upstream(device.mjpeg_url)
        except MjpegProxyError:
            return Response({"error": "No se pudo iniciar la transmisión"}, status=503)

        response = StreamingHttpResponse(
            iter_upstream_chunks(upstream),
            content_type=content_type,
        )
        response["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Accel-Buffering"] = "no"
        return response


class RemoteSessionSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = RemoteSession
        fields = ["id", "device", "device_name", "status", "started_at", "ended_at", "created_at"]
        read_only_fields = ["status", "started_at", "ended_at", "created_at"]

    def validate_device(self, device):
        request = self.context.get("request")
        if request and device.owner_id != request.user.pk:
            raise serializers.ValidationError("No autorizado")
        if self.instance and device.pk != self.instance.device_id:
            raise serializers.ValidationError("No se puede cambiar el dispositivo de una sesión")
        return device


class RemoteSessionViewSet(viewsets.ModelViewSet):
    serializer_class = RemoteSessionSerializer

    def get_queryset(self):
        expire_stale_sessions()
        return (
            RemoteSession.objects.filter(user=self.request.user)
            .select_related("device")
            .order_by("-created_at", "-pk")
        )

    def perform_create(self, serializer):
        expire_stale_sessions()
        device = serializer.validated_data["device"]
        if device.owner_id != self.request.user.pk:
            raise serializers.ValidationError({"device": "No autorizado"})
        with transaction.atomic():
            locked_device = Device.objects.select_for_update().filter(
                pk=device.pk,
                owner_id=self.request.user.pk,
            ).first()
            if locked_device is None:
                raise serializers.ValidationError({"device": "No autorizado"})
            existing = RemoteSession.objects.filter(
                user=self.request.user,
                device=locked_device,
                status=RemoteSession.Status.ACTIVE,
            ).order_by("-created_at", "-pk").first()
            if existing is not None:
                serializer.instance = existing
                self._session_reused = True
                return

            session = serializer.save(
                user=self.request.user,
                status=RemoteSession.Status.ACTIVE,
                started_at=timezone.now(),
            )
            AuditEvent.objects.create(
                actor=self.request.user,
                event_type="session.started",
                object_type="session",
                object_id=str(session.pk),
            )

    def create(self, request, *args, **kwargs):
        self._session_reused = False
        response = super().create(request, *args, **kwargs)
        if self._session_reused:
            response.status_code = 200
        return response

    def perform_destroy(self, instance):
        instance.status = RemoteSession.Status.CLOSED
        instance.ended_at = timezone.now()
        instance.save(update_fields=["status", "ended_at"])
        instance.operations.filter(status=OperationRequest.Status.PENDING).update(
            status=OperationRequest.Status.FAILED,
            result={"error": "session_closed"},
            completed_at=instance.ended_at,
        )
        AuditEvent.objects.create(
            actor=self.request.user,
            event_type="session.closed",
            object_type="session",
            object_id=str(instance.pk),
        )


class OperationSerializer(serializers.ModelSerializer):
    class Meta:
        model = OperationRequest
        fields = ["id", "session", "device", "action", "payload", "status", "result", "created_at", "completed_at"]
        read_only_fields = ["device", "status", "result", "created_at", "completed_at"]

    def validate(self, attrs):
        action = attrs.get("action")
        payload = attrs.get("payload")
        if not isinstance(payload, dict):
            raise serializers.ValidationError({"payload": "Debe ser un objeto JSON"})
        if action == "move":
            for key in ("dx", "dy"):
                value = payload.get(key)
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise serializers.ValidationError({"payload": f"{key} debe ser numérico"})
                if not math.isfinite(value) or abs(value) > 5000:
                    raise serializers.ValidationError({"payload": f"{key} fuera de rango"})
        elif action == "button":
            state = payload.get("state")
            if (
                payload.get("button") not in ("left", "right", "middle")
                or isinstance(state, bool)
                or state not in (0, 1)
            ):
                raise serializers.ValidationError({"payload": "Botón o estado inválido"})
        elif action == "key":
            keysym, state = payload.get("keysym"), payload.get("state")
            if isinstance(keysym, bool) or not isinstance(keysym, int) or not 0 <= keysym <= 0x1FFFFFF:
                raise serializers.ValidationError({"payload": "Tecla inválida"})
            if isinstance(state, bool) or state not in (0, 1):
                raise serializers.ValidationError({"payload": "Estado de tecla inválido"})
        elif action == "text":
            text = payload.get("text")
            if not isinstance(text, str) or len(text) > 512:
                raise serializers.ValidationError({"payload": "Texto inválido o demasiado extenso"})
        elif action in {"clear", "status"} and payload:
            raise serializers.ValidationError({"payload": "Esta operación no acepta parámetros"})
        return attrs


ALLOWED_ACTIONS = {"move", "button", "key", "text", "clear", "status"}


class OperationViewSet(viewsets.ModelViewSet):
    serializer_class = OperationSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return OperationRequest.objects.filter(requested_by=self.request.user).select_related("session", "device")

    def perform_create(self, serializer):
        expire_stale_sessions()
        session = serializer.validated_data["session"]
        if (
            session.user_id != self.request.user.pk
            or session.device.owner_id != self.request.user.pk
            or session.status != RemoteSession.Status.ACTIVE
        ):
            raise serializers.ValidationError({"session": "Sesión inválida o cerrada"})
        action = serializer.validated_data["action"]
        if action not in ALLOWED_ACTIONS:
            raise serializers.ValidationError({"action": "Operación no permitida"})
        operation = serializer.save(
            device=session.device,
            requested_by=self.request.user,
        )
        AuditEvent.objects.create(
            actor=self.request.user,
            event_type="operation.requested",
            object_type="operation",
            object_id=str(operation.pk),
            metadata={"action": action},
        )


class AgentHeartbeatView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({"error": "El cuerpo debe ser un objeto JSON"}, status=400)
        agent_id = request.headers.get("X-Deck-Agent-ID", "")
        token = request.headers.get("X-Deck-Agent-Token", "")
        credential = DeviceCredential.objects.select_related("device").filter(
            agent_id=agent_id,
            active=True,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
        ).first()
        if not credential:
            return Response({"error": "Credencial de agente inválida"}, status=401)
        announced_urls = {}
        for field in ("mjpeg_url", "control_url"):
            value = request.data.get(field)
            if value is not None and value != "":
                parsed = urlparse(value) if isinstance(value, str) else None
                if (
                    parsed is None
                    or parsed.scheme != "https"
                    or not parsed.hostname
                    or len(value) > 500
                ):
                    return Response({"error": f"{field} debe ser una URL HTTPS válida"}, status=400)
                announced_urls[field] = value
        credential.device.status = "online"
        credential.device.last_seen_at = timezone.now()
        update_fields = ["status", "last_seen_at"]
        for field, value in announced_urls.items():
            setattr(credential.device, field, value)
            update_fields.append(field)
        credential.device.save(update_fields=update_fields)
        pending = []
        if request.query_params.get("include_operations") == "true":
            with transaction.atomic():
                candidates = OperationRequest.objects.filter(
                    device=credential.device,
                    session__status=RemoteSession.Status.ACTIVE,
                    status=OperationRequest.Status.PENDING,
                ).filter(
                    Q(session__started_at__isnull=True)
                    | Q(session__started_at__gte=session_expiration_cutoff())
                ).order_by("created_at", "id").values("id", "action", "payload")[:25]
                for candidate in candidates:
                    claimed = OperationRequest.objects.filter(
                        id=candidate["id"],
                        status=OperationRequest.Status.PENDING,
                    ).update(status=OperationRequest.Status.RUNNING)
                    if claimed:
                        pending.append(candidate)
        return Response({
            "ok": True,
            "device_id": credential.device.pk,
            "operations": list(pending),
        })


class AgentOperationView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, operation_id):
        operation = self._operation(request, operation_id)
        if not operation:
            return Response({"error": "Operación no encontrada"}, status=404)
        return Response(OperationSerializer(operation).data)

    def post(self, request, operation_id):
        if not isinstance(request.data, dict):
            return Response({"error": "El cuerpo debe ser un objeto JSON"}, status=400)
        operation = self._operation(request, operation_id)
        if not operation:
            return Response({"error": "Operación no encontrada"}, status=404)
        result_status = request.data.get("status")
        result_payload = request.data.get("result", {})
        if not isinstance(result_status, str) or result_status not in (
            OperationRequest.Status.SUCCEEDED,
            OperationRequest.Status.FAILED,
        ):
            return Response({"error": "Estado de resultado inválido"}, status=400)
        if not isinstance(result_payload, dict):
            return Response({"error": "El resultado debe ser un objeto JSON"}, status=400)
        if len(json.dumps(result_payload, ensure_ascii=False)) > 16384:
            return Response({"error": "El resultado es demasiado grande"}, status=413)
        if operation.status != OperationRequest.Status.RUNNING:
            return Response({"error": "La operación no está en ejecución"}, status=409)
        operation.status = result_status
        operation.result = result_payload
        operation.completed_at = timezone.now()
        operation.save(update_fields=["status", "result", "completed_at"])
        AuditEvent.objects.create(
            actor=operation.requested_by,
            event_type=f"operation.{result_status}",
            object_type="operation",
            object_id=str(operation.pk),
            metadata={"action": operation.action},
        )
        return Response(OperationSerializer(operation).data)

    def _operation(self, request, operation_id):
        agent_id = request.headers.get("X-Deck-Agent-ID", "")
        token = request.headers.get("X-Deck-Agent-Token", "")
        credential = DeviceCredential.objects.select_related("device").filter(
            agent_id=agent_id,
            active=True,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
        ).first()
        if not credential:
            return None
        return OperationRequest.objects.filter(
            id=operation_id,
            device=credential.device,
            session__status=RemoteSession.Status.ACTIVE,
        ).filter(
            Q(session__started_at__isnull=True)
            | Q(session__started_at__gte=session_expiration_cutoff())
        ).first()
