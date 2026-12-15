from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from backend.apps.audit.models import AuditEvent
from backend.apps.operations.models import OperationRequest
from backend.apps.sessions.models import RemoteSession


def session_expiration_cutoff(now=None):
    now = now or timezone.now()
    return now - timedelta(seconds=settings.REMOTE_SESSION_MAX_AGE_SECONDS)


def expire_stale_sessions(now=None):
    now = now or timezone.now()
    cutoff = session_expiration_cutoff(now)
    with transaction.atomic():
        sessions = list(
            RemoteSession.objects.select_for_update()
            .filter(status=RemoteSession.Status.ACTIVE)
            .filter(started_at__lt=cutoff)
            .select_related("user")
        )
        for session in sessions:
            session.status = RemoteSession.Status.EXPIRED
            session.ended_at = now
            session.save(update_fields=["status", "ended_at"])
            session.operations.filter(
                status=OperationRequest.Status.PENDING,
            ).update(
                status=OperationRequest.Status.FAILED,
                result={"error": "session_expired"},
                completed_at=now,
            )
            AuditEvent.objects.create(
                actor=session.user,
                event_type="session.expired",
                object_type="session",
                object_id=str(session.pk),
            )
    return len(sessions)
