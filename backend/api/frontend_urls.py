from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.urls import path


@ensure_csrf_cookie
def login_page(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "login.html")


@login_required(login_url="/login/")
def dashboard(request):
    return render(request, "dashboard.html")


urlpatterns = [
    path("login/", login_page, name="login"),
    path("dashboard/", dashboard, name="dashboard"),
]
