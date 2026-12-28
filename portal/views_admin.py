from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required

from .forms import AdminDecisionForm, HolidayFileUploadForm, HolidayForm
from .models import (
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    NightAllowanceRequest,
)
from .services import (
    decide_cr_redemption,
    decide_cr_request,
    decide_leave_request,
    decide_night_allowance_request,
    delete_holiday_if_unused,
)

User = get_user_model()


@admin_required
def admin_home(request):
    context = {
        "pending_cr_count": CRRequest.objects.filter(status=CRRequest.Status.PENDING).count(),
        "pending_redemption_count": CRRedemption.objects.filter(
            status=CRRedemption.Status.PENDING
        ).count(),
        "pending_leave_count": LeaveRequest.objects.filter(
            status=LeaveRequest.Status.PENDING
        ).count(),
        "pending_night_allowance_count": NightAllowanceRequest.objects.filter(
            status=NightAllowanceRequest.Status.PENDING
        ).count(),
        "holiday_count": Holiday.objects.count(),
    }
    return render(request, "portal/admin/home.html", context)


@admin_required
def admin_cr_manage(request):
    pending_crs = (
        CRRequest.objects.filter(status=CRRequest.Status.PENDING)
        .select_related("employee", "shift")
    )
    all_crs = (
        CRRequest.objects.select_related("employee", "shift")
        .prefetch_related("redemptions")
    )
    return render(
        request,
        "portal/admin/cr_manage.html",
        {
            "pending_crs": pending_crs,
            "all_crs": all_crs,
        },
    )


@admin_required
@require_POST
def admin_cr_decide(request, pk: int):
    get_object_or_404(CRRequest, pk=pk)
    form = AdminDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid CR decision submission.")
        return redirect("portal:admin_cr_manage")

    try:
        cr_request = decide_cr_request(
            cr_request_id=pk,
            action=form.cleaned_data["action"],
            admin_remark=form.cleaned_data["admin_remark"],
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"CR request for {cr_request.employee.username} ({cr_request.holiday_date}) "
            f"marked as {cr_request.status}.",
        )
    return redirect("portal:admin_cr_manage")


@admin_required
def admin_cr_redemption_manage(request):
    pending_redemptions = CRRedemption.objects.filter(
        status=CRRedemption.Status.PENDING
    ).select_related("employee", "cr_request")
    all_redemptions = CRRedemption.objects.select_related("employee", "cr_request")
    return render(
        request,
        "portal/admin/cr_redemption_manage.html",
        {
            "pending_redemptions": pending_redemptions,
            "all_redemptions": all_redemptions,
        },
    )


@admin_required
@require_POST
def admin_cr_redemption_decide(request, pk: int):
    get_object_or_404(CRRedemption, pk=pk)
    form = AdminDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid CR redemption decision submission.")
        return redirect("portal:admin_cr_redemption_manage")

    try:
        redemption = decide_cr_redemption(
            redemption_id=pk,
            action=form.cleaned_data["action"],
            admin_remark=form.cleaned_data["admin_remark"],
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"CR redemption for {redemption.employee.username} (credit month {redemption.redeem_month}) "
            f"marked as {redemption.status}.",
        )
    return redirect("portal:admin_cr_redemption_manage")


@admin_required
def admin_leave_manage(request):
    pending_leaves = LeaveRequest.objects.filter(
        status=LeaveRequest.Status.PENDING
    ).select_related("employee")
    all_leaves = LeaveRequest.objects.select_related("employee")
    return render(
        request,
        "portal/admin/leave_manage.html",
        {
            "pending_leaves": pending_leaves,
            "all_leaves": all_leaves,
        },
    )


@admin_required
@require_POST
def admin_leave_decide(request, pk: int):
    get_object_or_404(LeaveRequest, pk=pk)
    form = AdminDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid leave decision submission.")
        return redirect("portal:admin_leave_manage")

    try:
        leave_request = decide_leave_request(
            leave_id=pk,
            action=form.cleaned_data["action"],
            admin_remark=form.cleaned_data["admin_remark"],
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"Leave request for {leave_request.employee.username} marked as {leave_request.status}.",
        )
    return redirect("portal:admin_leave_manage")


@admin_required
def admin_holidays_manage(request):
    upload_form = HolidayFileUploadForm()
    holiday_form = HolidayForm()

    if request.method == "POST":
        form_type = request.POST.get("form_type")
        if form_type == "upload_pdf":
            upload_form = HolidayFileUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                uploaded_file = upload_form.cleaned_data["pdf_file"]
                HolidayFile.objects.create(
                    file_name=uploaded_file.name,
                    uploaded_by=request.user,
                    file_data=uploaded_file.read(),
                )
                messages.success(request, f"Uploaded holiday calendar PDF: {uploaded_file.name}")
                return redirect("portal:admin_holidays_manage")
        elif form_type == "add_holiday":
            holiday_form = HolidayForm(request.POST)
            if holiday_form.is_valid():
                holiday = holiday_form.save()
                messages.success(
                    request,
                    f"Confirmed holiday: {holiday.holiday_date} - {holiday.holiday_name}",
                )
                return redirect("portal:admin_holidays_manage")

    holiday_files = HolidayFile.objects.select_related("uploaded_by").defer("file_data")
    holidays = Holiday.objects.select_related("source_file").defer("source_file__file_data")
    return render(
        request,
        "portal/admin/holidays_manage.html",
        {
            "upload_form": upload_form,
            "holiday_form": holiday_form,
            "holiday_files": holiday_files,
            "holidays": holidays,
        },
    )


@admin_required
@require_POST
def admin_holiday_delete(request, pk: int):
    get_object_or_404(Holiday, pk=pk)
    try:
        delete_holiday_if_unused(pk)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(request, "Holiday deleted.")
    return redirect("portal:admin_holidays_manage")


@admin_required
def admin_night_allowance_manage(request):
    pending_night_allowances = NightAllowanceRequest.objects.filter(
        status=NightAllowanceRequest.Status.PENDING
    ).select_related("employee", "shift")

    all_night_allowances = NightAllowanceRequest.objects.select_related("employee", "shift")
    selected_employee = (request.GET.get("employee") or "").strip()
    selected_status = (request.GET.get("status") or "").strip()
    selected_month = (request.GET.get("month") or "").strip()

    if selected_employee.isdigit():
        all_night_allowances = all_night_allowances.filter(employee_id=int(selected_employee))
    if selected_status in NightAllowanceRequest.Status.values:
        all_night_allowances = all_night_allowances.filter(status=selected_status)
    if selected_month:
        all_night_allowances = all_night_allowances.filter(night_month=selected_month)

    employees = User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
    return render(
        request,
        "portal/admin/night_allowance_manage.html",
        {
            "pending_night_allowances": pending_night_allowances,
            "all_night_allowances": all_night_allowances,
            "employees": employees,
            "status_choices": NightAllowanceRequest.Status.choices,
            "selected_employee": selected_employee,
            "selected_status": selected_status,
            "selected_month": selected_month,
        },
    )


@admin_required
@require_POST
def admin_night_allowance_decide(request, pk: int):
    get_object_or_404(NightAllowanceRequest, pk=pk)
    form = AdminDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid Night Allowance decision submission.")
        return redirect("portal:admin_night_allowance_manage")

    try:
        req = decide_night_allowance_request(
            request_id=pk,
            action=form.cleaned_data["action"],
            admin_remark=form.cleaned_data["admin_remark"],
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"Night Allowance for {req.employee.username} ({req.night_date}) "
            f"marked as {req.status}.",
        )
    return redirect("portal:admin_night_allowance_manage")
