from __future__ import annotations

import re
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)

User = get_user_model()
NIGHT_SHIFT_CODE = "S3"


def get_selectable_attendance_dates(today: date | None = None) -> list[date]:
    current = today or timezone.localdate()
    return [current - timedelta(days=offset) for offset in range(5)]


def get_eligible_cr_holidays(employee) -> list[dict]:
    attendances = {
        att.att_date: att
        for att in Attendance.objects.filter(
            employee=employee,
            status=Attendance.Status.PRESENT,
        ).select_related("shift")
    }
    if not attendances:
        return []

    existing_cr_dates = set(
        CRRequest.objects.filter(employee=employee).values_list("holiday_date", flat=True)
    )
    holidays = Holiday.objects.filter(holiday_date__in=attendances.keys()).order_by("-holiday_date")

    eligible: list[dict] = []
    for holiday in holidays:
        if holiday.holiday_date not in existing_cr_dates:
            eligible.append(
                {
                    "holiday": holiday,
                    "attendance": attendances[holiday.holiday_date],
                    "holiday_month": holiday.holiday_date.strftime("%Y-%m"),
                }
            )
    return eligible


def get_available_credited_crs(employee) -> QuerySet[CRRequest]:
    return (
        CRRequest.objects.filter(
            employee=employee,
            status=CRRequest.Status.CREDITED,
        )
        .exclude(
            redemptions__status__in=[
                CRRedemption.Status.PENDING,
                CRRedemption.Status.REDEEMED,
            ]
        )
        .select_related("shift")
        .order_by("credited_month", "holiday_date")
    )


def submit_attendance(employee, att_date: date, shift: Shift) -> Attendance:
    with transaction.atomic():
        attendance = Attendance(
            employee=employee,
            att_date=att_date,
            shift=shift,
            in_time=shift.in_time,
            out_time=shift.out_time,
            status=Attendance.Status.PRESENT,
        )
        attendance.full_clean()
        attendance.save()
        return attendance


def submit_cr_request(
    employee,
    holiday_date: date,
    shift: Shift,
    holiday_month: str | None = None,
) -> CRRequest:
    with transaction.atomic():
        resolved_month = (holiday_month or "").strip() or holiday_date.strftime("%Y-%m")
        cr_request = CRRequest(
            employee=employee,
            holiday_date=holiday_date,
            holiday_month=resolved_month,
            shift=shift,
        )
        cr_request.full_clean()
        cr_request.save()
        return cr_request


def submit_cr_redemption(
    employee,
    cr_request: CRRequest,
    from_date: date,
    to_date: date,
) -> CRRedemption:
    with transaction.atomic():
        User.objects.select_for_update().get(pk=employee.pk)
        locked_cr = CRRequest.objects.select_for_update().get(pk=cr_request.pk)
        redemption = CRRedemption(
            employee=employee,
            cr_request=locked_cr,
            redeem_month=locked_cr.credited_month,
            from_date=from_date,
            to_date=to_date,
        )
        redemption.full_clean()
        redemption.save()
        return redemption


def submit_leave_request(
    employee,
    leave_type: str,
    from_date: date,
    to_date: date,
) -> LeaveRequest:
    with transaction.atomic():
        User.objects.select_for_update().get(pk=employee.pk)
        leave_request = LeaveRequest(
            employee=employee,
            leave_type=leave_type,
            from_date=from_date,
            to_date=to_date,
        )
        leave_request.full_clean()
        leave_request.save()
        return leave_request


def decide_cr_request(cr_request_id: int, action: str, admin_remark: str = "") -> CRRequest:
    if action not in {"approve", "reject"}:
        raise ValidationError("Invalid decision action.")

    with transaction.atomic():
        cr_request = CRRequest.objects.select_for_update().get(pk=cr_request_id)
        if cr_request.status != CRRequest.Status.PENDING:
            raise ValidationError("This CR request has already been decided.")

        if action == "approve":
            cr_request.status = CRRequest.Status.CREDITED
            cr_request.credited_month = cr_request.holiday_month
        else:
            cr_request.status = CRRequest.Status.REJECTED
            cr_request.credited_month = ""

        cr_request.admin_remark = admin_remark.strip()
        cr_request.decided_at = timezone.now()
        cr_request.save(update_fields=["status", "credited_month", "admin_remark", "decided_at"])
        return cr_request


def decide_cr_redemption(
    redemption_id: int,
    action: str,
    admin_remark: str = "",
) -> CRRedemption:
    if action not in {"approve", "reject"}:
        raise ValidationError("Invalid decision action.")

    with transaction.atomic():
        redemption = CRRedemption.objects.select_for_update().get(pk=redemption_id)
        if redemption.status != CRRedemption.Status.PENDING:
            raise ValidationError("This CR redemption request has already been decided.")

        cr_request = CRRequest.objects.select_for_update().get(pk=redemption.cr_request_id)
        now = timezone.now()

        if action == "approve":
            if cr_request.status != CRRequest.Status.CREDITED:
                raise ValidationError("Linked CR request is no longer in CREDITED status.")
            redemption.status = CRRedemption.Status.REDEEMED
            redemption.admin_remark = admin_remark.strip()
            redemption.decided_at = now
            redemption.save(update_fields=["status", "admin_remark", "decided_at"])

            cr_request.status = CRRequest.Status.REDEEMED
            cr_request.save(update_fields=["status"])
        else:
            redemption.status = CRRedemption.Status.REJECTED
            redemption.admin_remark = admin_remark.strip()
            redemption.decided_at = now
            redemption.save(update_fields=["status", "admin_remark", "decided_at"])

        return redemption


def decide_leave_request(leave_id: int, action: str, admin_remark: str = "") -> LeaveRequest:
    if action not in {"approve", "reject"}:
        raise ValidationError("Invalid decision action.")

    with transaction.atomic():
        leave_request = LeaveRequest.objects.select_for_update().get(pk=leave_id)
        if leave_request.status != LeaveRequest.Status.PENDING:
            raise ValidationError("This leave request has already been decided.")

        leave_request.status = (
            LeaveRequest.Status.APPROVED if action == "approve" else LeaveRequest.Status.REJECTED
        )
        leave_request.admin_remark = admin_remark.strip()
        leave_request.decided_at = timezone.now()
        leave_request.save(update_fields=["status", "admin_remark", "decided_at"])
        return leave_request


def get_eligible_night_shifts(employee) -> list[dict]:
    existing_dates = set(
        NightAllowanceRequest.objects.filter(employee=employee).values_list(
            "night_date", flat=True
        )
    )
    night_attendances = (
        Attendance.objects.filter(
            employee=employee,
            shift__shift_code=NIGHT_SHIFT_CODE,
            status=Attendance.Status.PRESENT,
        )
        .select_related("shift")
        .order_by("-att_date")
    )
    eligible: list[dict] = []
    for att in night_attendances:
        if att.att_date not in existing_dates:
            eligible.append(
                {
                    "attendance": att,
                    "night_date": att.att_date,
                    "night_month": att.att_date.strftime("%Y-%m"),
                    "shift": att.shift,
                }
            )
    return eligible


def submit_night_allowance_request(employee, night_date: date) -> NightAllowanceRequest:
    with transaction.atomic():
        User.objects.select_for_update().get(pk=employee.pk)
        attendance = (
            Attendance.objects.select_related("shift")
            .filter(
                employee=employee,
                att_date=night_date,
                shift__shift_code=NIGHT_SHIFT_CODE,
                status=Attendance.Status.PRESENT,
            )
            .first()
        )
        if attendance is None:
            raise ValidationError(
                {
                    "night_date": (
                        "You must mark Present on Night shift (S3) for this date "
                        "before applying for Night Allowance."
                    )
                }
            )
        if NightAllowanceRequest.objects.filter(
            employee=employee, night_date=night_date
        ).exists():
            raise ValidationError(
                {"night_date": "A Night Allowance request already exists for this date."}
            )
        req = NightAllowanceRequest(
            employee=employee,
            night_date=night_date,
            night_month=night_date.strftime("%Y-%m"),
            shift=attendance.shift,
        )
        req.full_clean()
        req.save()
        return req


def submit_all_eligible_night_allowances(employee) -> list[NightAllowanceRequest]:
    with transaction.atomic():
        User.objects.select_for_update().get(pk=employee.pk)
        eligible = get_eligible_night_shifts(employee)
        created: list[NightAllowanceRequest] = []
        for item in eligible:
            req = NightAllowanceRequest(
                employee=employee,
                night_date=item["night_date"],
                night_month=item["night_month"],
                shift=item["shift"],
            )
            req.full_clean()
            req.save()
            created.append(req)
        return created


def decide_night_allowance_request(
    request_id: int,
    action: str,
    admin_remark: str = "",
) -> NightAllowanceRequest:
    if action not in {"approve", "reject"}:
        raise ValidationError("Invalid decision action.")

    with transaction.atomic():
        req = NightAllowanceRequest.objects.select_for_update().get(pk=request_id)
        if req.status != NightAllowanceRequest.Status.PENDING:
            raise ValidationError("This Night Allowance request has already been decided.")

        req.status = (
            NightAllowanceRequest.Status.APPROVED
            if action == "approve"
            else NightAllowanceRequest.Status.REJECTED
        )
        req.admin_remark = admin_remark.strip()
        req.decided_at = timezone.now()
        req.save(update_fields=["status", "admin_remark", "decided_at"])
        return req


def delete_holiday_if_unused(holiday_id: int) -> None:
    with transaction.atomic():
        holiday = Holiday.objects.select_for_update().get(pk=holiday_id)
        if CRRequest.objects.filter(holiday_date=holiday.holiday_date).exists():
            raise ValidationError(
                "Cannot delete this holiday because one or more CR requests reference it."
            )
        holiday.delete()


def sanitize_download_filename(filename: str) -> str:
    base = re.split(r"[/\\]", filename or "")[-1]
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    if not cleaned:
        return "holiday_calendar.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned
