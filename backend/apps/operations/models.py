from django.conf import settings
from django.db import models
from backend.apps.devices.models import Device
from backend.apps.sessions.models import RemoteSession


class OperationRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        RUNNING = "running", "Ejecutando"
        SUCCEEDED = "succeeded", "Completada"
        FAILED = "failed", "Fallida"

    session = models.ForeignKey(RemoteSession, on_delete=models.CASCADE, related_name="operations")
    device = models.ForeignKey(Device, on_delete=models.CASCADE)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    action = models.CharField(max_length=80)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
