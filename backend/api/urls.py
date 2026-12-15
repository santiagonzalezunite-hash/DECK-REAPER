from django.urls import path
from rest_framework.routers import DefaultRouter
from backend.api.views import (
    AgentHeartbeatView,
    AgentOperationView,
    CurrentUserView,
    DeviceViewSet,
    DeviceMjpegStreamView,
    RegisterView,
    RemoteSessionViewSet,
    OperationViewSet,
    SessionLoginView,
    SessionLogoutView,
    SessionTokenView,
)

router = DefaultRouter()
router.register("devices", DeviceViewSet, basename="device")
router.register("sessions", RemoteSessionViewSet, basename="session")
router.register("operations", OperationViewSet, basename="operation")

urlpatterns = [
    path("auth/register/", RegisterView.as_view()),
    path("auth/login/", SessionLoginView.as_view()),
    path("auth/logout/", SessionLogoutView.as_view()),
    path("auth/me/", CurrentUserView.as_view()),
    path("auth/token/", SessionTokenView.as_view()),
    path("devices/<int:device_id>/stream/", DeviceMjpegStreamView.as_view(), name="device-mjpeg-stream"),
    path("agent/heartbeat/", AgentHeartbeatView.as_view()),
    path("agent/operations/<int:operation_id>/", AgentOperationView.as_view()),
] + router.urls
