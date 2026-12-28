from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render

from accounts.decorators import employee_required

from .forms import (
    AttendanceForm,
    CRRedemptionForm,
    CRRequestForm,
    LeaveRequestForm,
    NightAllowanceRequestForm,
)
from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)
from .services import (
    NIGHT_SHIFT_CODE,
    get_available_credited_crs,
    get_eligible_cr_holidays,
    get_eligible_night_shifts,
    submit_all_eligible_night_allowances,
    submit_attendance,
    submit_cr_redemption,
    submit_cr_request,
    submit_leave_request,
    submit_night_allowance_request,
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
    eligible_night_shifts = get_eligible_night_shifts(user)
    context = {
        "eligible_holidays": eligible_holidays,
        "eligible_night_shifts": eligible_night_shifts[:5],
        "eligible_night_count": len(eligible_night_shifts),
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
        "pending_night_allowance_count": NightAllowanceRequest.objects.filter(
            employee=user, status=NightAllowanceRequest.Status.PENDING
        ).count(),
        "approved_night_allowance_count": NightAllowanceRequest.objects.filter(
            employee=user, status=NightAllowanceRequest.Status.APPROVED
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
                attendance = submit_attendance(
                    employee=user,
                    att_date=form.cleaned_data["att_date"],
                    shift=form.cleaned_data["shift"],
                )
            except ValidationError as exc:
                _add_validation_errors(form, exc)
            else:
                if attendance.shift.shift_code == NIGHT_SHIFT_CODE:
                    messages.success(
                        request,
                        "Attendance marked as PRESENT (S3 Night). "
                        "You are eligible to apply for Night Allowance.",
                    )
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
    night_allowance_map = dict(
        NightAllowanceRequest.objects.filter(employee=user).values_list("night_date", "status")
    )
    attendance_rows = [
        {
            "attendance": att,
            "holiday_name": holiday_map.get(att.att_date),
            "is_cr_eligible": (att.att_date in holiday_map)
            and (att.att_date not in existing_cr_dates),
            "has_cr_request": att.att_date in existing_cr_dates,
            "is_night_shift": att.shift.shift_code == NIGHT_SHIFT_CODE,
            "is_night_allowance_eligible": (att.shift.shift_code == NIGHT_SHIFT_CODE)
            and (att.att_date not in night_allowance_map),
            "night_allowance_status": night_allowance_map.get(att.att_date),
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


@employee_required
def employee_night_allowance(request):
    user = request.user
    if request.method == "POST":
        if request.POST.get("apply_all") == "1":
            try:
                created = submit_all_eligible_night_allowances(user)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                if created:
                    messages.success(
                        request,
                        f"Submitted {len(created)} Night Allowance request(s) for Admin approval.",
                    )
                else:
                    messages.info(request, "No eligible Night shifts pending application.")
                return redirect("portal:employee_night_allowance")
            form = NightAllowanceRequestForm(user)
        else:
            form = NightAllowanceRequestForm(user, request.POST)
            if form.is_valid():
                try:
                    submit_night_allowance_request(
                        employee=user,
                        night_date=form.cleaned_data["night_date"],
                    )
                except ValidationError as exc:
                    _add_validation_errors(form, exc)
                else:
                    messages.success(
                        request,
                        "Night Allowance request submitted for Admin approval.",
                    )
                    return redirect("portal:employee_night_allowance")
    else:
        form = NightAllowanceRequestForm(user)

    eligible_night_shifts = get_eligible_night_shifts(user)
    night_allowance_requests = NightAllowanceRequest.objects.filter(
        employee=user
    ).select_related("shift")
    return render(
        request,
        "portal/employee/night_allowance.html",
        {
            "form": form,
            "eligible_night_shifts": eligible_night_shifts,
            "night_allowance_requests": night_allowance_requests,
        },
    )
