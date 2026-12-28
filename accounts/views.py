from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


class PortalLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class PortalLogoutView(LogoutView):
    next_page = "accounts:login"


def role_redirect_view(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.is_admin_role:
        return redirect("portal:admin_home")
    if request.user.is_employee_role:
        return redirect("portal:employee_home")
    raise PermissionDenied("Unknown user role.")
