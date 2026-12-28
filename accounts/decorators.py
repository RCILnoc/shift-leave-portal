from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_admin_role:
            raise PermissionDenied("Admin role required.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def employee_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_employee_role:
            raise PermissionDenied("Employee role required.")
        return view_func(request, *args, **kwargs)

    return _wrapped
