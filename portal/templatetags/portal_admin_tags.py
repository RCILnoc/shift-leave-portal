from __future__ import annotations

from django import template
from django.contrib.auth import get_user_model
from django.utils import timezone

from portal.models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    LeaveRequest,
    NightAllowanceRequest,
)

register = template.Library()
User = get_user_model()


@register.simple_tag
def get_admin_kpi_stats() -> dict:
    today = timezone.localdate()
    return {
        "active_employees": User.objects.filter(
            role=User.Role.EMPLOYEE, is_active=True
        ).count(),
        "total_users": User.objects.count(),
        "attendance_today": Attendance.objects.filter(att_date=today).count(),
        "attendance_total": Attendance.objects.count(),
        "night_shifts_total": Attendance.objects.filter(shift__shift_code="S3").count(),
        "pending_cr": CRRequest.objects.filter(status=CRRequest.Status.PENDING).count(),
        "pending_redemptions": CRRedemption.objects.filter(
            status=CRRedemption.Status.PENDING
        ).count(),
        "pending_leaves": LeaveRequest.objects.filter(
            status=LeaveRequest.Status.PENDING
        ).count(),
        "pending_night_allowances": NightAllowanceRequest.objects.filter(
            status=NightAllowanceRequest.Status.PENDING
        ).count(),
        "holidays_count": Holiday.objects.count(),
    }
