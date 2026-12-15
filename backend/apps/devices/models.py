from django.conf import settings
from django.db import models


class Device(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices")
    name = models.CharField(max_length=120)
    platform = models.CharField(max_length=50, default="linux")
    status = models.CharField(max_length=20, default="offline")
    last_seen_at = models.DateTimeField(null=True, blank=True)
    mjpeg_url = models.URLField(max_length=500, blank=True)
    control_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class DeviceCredential(models.Model):
    device = models.OneToOneField(Device, on_delete=models.CASCADE, related_name="credential")
    agent_id = models.CharField(max_length=120, unique=True)
    token_hash = models.CharField(max_length=128)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)