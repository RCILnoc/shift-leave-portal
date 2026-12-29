from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render

from accounts.decorators import employee_required

from .forms import AttendanceForm, CRRedemptionForm, CRRequestForm, LeaveRequestForm
from .models import Attendance, CRRedemption, CRRequest, Holiday, LeaveRequest, Shift
from .services import (
    get_available_credited_crs,
    get_eligible_cr_holidays,
    submit_attendance,
    submit_cr_redemption,
    submit_cr_request,
    submit_leave_request,
)


def _add_validation_errors(form, exc: ValidationError) -> None:
    if hasattr(exc, "message_dict"):
        for field, msgs in exc.message_dict.items():
            target = field if field in form.fields else None
            for msg in msgs:
                form.add_error(target, msg)
    else:
        for msg in exc.messages:
            form.add_error(None, msg)


@employee_required
def employee_home(request):
    user = request.user
    eligible_holidays = get_eligible_cr_holidays(user)
    context = {
        "eligible_holidays": eligible_holidays,
        "attendance_count": Attendance.objects.filter(employee=user).count(),
        "pending_cr_count": CRRequest.objects.filter(
            employee=user, status=CRRequest.Status.PENDING
        ).count(),
        "credited_cr_count": get_available_credited_crs(user).count(),
        "pending_redemption_count": CRRedemption.objects.filter(
            employee=user, status=CRRedemption.Status.PENDING
        ).count(),
        "pending_leave_count": LeaveRequest.objects.filter(
            employee=user, status=LeaveRequest.Status.PENDING
        ).count(),
    }
    return render(request, "portal/employee/home.html", context)


@employee_required
def employee_attendance(request):
    user = request.user
    if request.method == "POST":
        form = AttendanceForm(user, request.POST)
        if form.is_valid():
            try:
                submit_attendance(
                    employee=user,
                    att_date=form.cleaned_data["att_date"],
                    shift=form.cleaned_data["shift"],
                )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            except IntegrityError:
                form.add_error(None, "Attendance is already marked for this date.")
            else:
                messages.success(request, "Attendance marked as PRESENT.")
                return redirect("portal:employee_attendance")
    else:
        form = AttendanceForm(user)

    shifts = Shift.objects.all()
    attendances = list(Attendance.objects.filter(employee=user).select_related("shift"))
    holiday_map = dict(
        Holiday.objects.filter(
            holiday_date__in=[a.att_date for a in attendances]
        ).values_list("holiday_date", "holiday_name")
    )
    existing_cr_dates = set(
        CRRequest.objects.filter(employee=user).values_list("holiday_date", flat=True)
    )
    attendance_rows = [
        {
            "attendance": att,
            "holiday_name": holiday_map.get(att.att_date),
            "is_cr_eligible": (att.att_date in holiday_map)
            and (att.att_date not in existing_cr_dates),
            "has_cr_request": att.att_date in existing_cr_dates,
        }
        for att in attendances
    ]
    return render(
        request,
        "portal/employee/attendance.html",
        {
            "shifts": shifts,
            "form": form,
            "attendance_rows": attendance_rows,
        },
    )


@employee_required
def employee_cr(request):
    user = request.user
    if request.method == "POST":
        form = CRRequestForm(user, request.POST)
        if form.is_valid():
            try:
                submit_cr_request(
                    employee=user,
                    holiday_date=form.cleaned_data["holiday_date"],
                    shift=form.cleaned_data["shift"],
                    holiday_month=form.cleaned_data["holiday_month"],
                )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            except IntegrityError:
                form.add_error(None, "A CR request for this holiday date already exists.")
            else:
                messages.success(request, "CR request submitted for Admin approval.")
                return redirect("portal:employee_cr")
    else:
        form = CRRequestForm(user)

    eligible_holidays = get_eligible_cr_holidays(user)
    cr_requests = (
        CRRequest.objects.filter(employee=user)
        .select_related("shift")
        .prefetch_related("redemptions")
    )
    return render(
        request,
        "portal/employee/cr_list.html",
        {
            "eligible_holidays": eligible_holidays,
            "form": form,
            "cr_requests": cr_requests,
        },
    )


@employee_required
def employee_cr_redeem(request):
    user = request.user
    if request.method == "POST":
        form = CRRedemptionForm(user, request.POST)
        if form.is_valid():
            try:
                submit_cr_redemption(
                    employee=user,
                    cr_request=form.cleaned_data["cr_request"],
                    from_date=form.cleaned_data["from_date"],
                    to_date=form.cleaned_data["to_date"],
                )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            else:
                messages.success(request, "CR redemption request submitted for Admin approval.")
                return redirect("portal:employee_cr_redeem")
    else:
        form = CRRedemptionForm(user)

    available_crs = get_available_credited_crs(user)
    redemptions = CRRedemption.objects.filter(employee=user).select_related("cr_request")
    return render(
        request,
        "portal/employee/cr_redeem.html",
        {
            "form": form,
            "available_crs": available_crs,
            "redemptions": redemptions,
        },
    )


@employee_required
def employee_leave(request):
    user = request.user
    if request.method == "POST":
        form = LeaveRequestForm(user, request.POST)
        if form.is_valid():
            try:
                submit_leave_request(
                    employee=user,
                    leave_type=form.cleaned_data["leave_type"],
                    from_date=form.cleaned_data["from_date"],
                    to_date=form.cleaned_data["to_date"],
                )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            else:
                messages.success(request, "Leave request submitted for Admin approval.")
                return redirect("portal:employee_leave")
    else:
        form = LeaveRequestForm(user)

    leave_requests = LeaveRequest.objects.filter(employee=user)
    return render(
        request,
        "portal/employee/leave_list.html",
        {
            "form": form,
            "leave_requests": leave_requests,
        },
    )
