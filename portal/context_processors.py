from __future__ import annotations

from .models import CRRedemption, CRRequest, LeaveRequest, NightAllowanceRequest
from .services import get_eligible_cr_holidays, get_eligible_night_shifts


def portal_nav_badges(request) -> dict:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}

    if getattr(user, "is_admin_role", False):
        pending_cr = CRRequest.objects.filter(status=CRRequest.Status.PENDING).count()
        pending_red = CRRedemption.objects.filter(status=CRRedemption.Status.PENDING).count()
        pending_leave = LeaveRequest.objects.filter(status=LeaveRequest.Status.PENDING).count()
        pending_na = NightAllowanceRequest.objects.filter(
            status=NightAllowanceRequest.Status.PENDING
        ).count()
        return {
            "nav_pending_cr": pending_cr,
            "nav_pending_redemptions": pending_red,
            "nav_pending_leaves": pending_leave,
            "nav_pending_night_allowances": pending_na,
            "nav_total_pending": pending_cr + pending_red + pending_leave + pending_na,
        }

    if getattr(user, "is_employee_role", False):
        return {
            "nav_eligible_cr_count": len(get_eligible_cr_holidays(user)),
            "nav_eligible_night_count": len(get_eligible_night_shifts(user)),
        }

    return {}
