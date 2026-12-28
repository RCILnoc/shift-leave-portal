from __future__ import annotations

import logging

from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

logger = logging.getLogger("portal")


def _client_ip(request) -> str:
    if getattr(settings, "BEHIND_PROXY", False):
        forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return (request.META.get("REMOTE_ADDR") or "unknown").strip()


class PortalLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def _throttle_key(self, request) -> str:
        username = (request.POST.get("username") or "").strip().lower() or "_"
        return f"portal:login_fail:{_client_ip(request)}:{username}"

    def post(self, request, *args, **kwargs):
        max_attempts = getattr(settings, "LOGIN_MAX_ATTEMPTS", 10)
        key = self._throttle_key(request)
        if max_attempts > 0 and (cache.get(key) or 0) >= max_attempts:
            form = self.get_form()
            form.add_error(
                None,
                "Too many failed sign-in attempts. Please wait a few minutes and try again.",
            )
            logger.warning("Blocked rate-limited login attempt for key=%s", key)
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        key = self._throttle_key(self.request)
        lockout = getattr(settings, "LOGIN_LOCKOUT_SECONDS", 900)
        attempts = (cache.get(key) or 0) + 1
        cache.set(key, attempts, timeout=lockout)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self._throttle_key(self.request))
        return super().form_valid(form)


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
