from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required

from .filters import (
    month_date_bounds,
    paginate_queryset,
    parse_int,
    parse_iso_date,
    parse_month_str,
)
from .forms import AdminDecisionForm, HolidayFileUploadForm, HolidayForm
from .models import (
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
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
    pending_crs = CRRequest.objects.filter(status=CRRequest.Status.PENDING).select_related(
        "employee", "shift"
    )
    all_crs = CRRequest.objects.select_related("employee", "shift").prefetch_related("redemptions")

    emp_id = parse_int(request.GET.get("employee"))
    shift_id = parse_int(request.GET.get("shift"))
    selected_status = (request.GET.get("status") or "").strip()
    selected_month = parse_month_str(request.GET.get("month"))
    from_date = parse_iso_date(request.GET.get("from_date"))
    to_date = parse_iso_date(request.GET.get("to_date"))

    if emp_id is not None:
        pending_crs = pending_crs.filter(employee_id=emp_id)
        all_crs = all_crs.filter(employee_id=emp_id)
    if shift_id is not None:
        pending_crs = pending_crs.filter(shift_id=shift_id)
        all_crs = all_crs.filter(shift_id=shift_id)
    if selected_month:
        pending_crs = pending_crs.filter(holiday_month=selected_month)
        all_crs = all_crs.filter(holiday_month=selected_month)
    if from_date is not None:
        pending_crs = pending_crs.filter(holiday_date__gte=from_date)
        all_crs = all_crs.filter(holiday_date__gte=from_date)
    if to_date is not None:
        pending_crs = pending_crs.filter(holiday_date__lte=to_date)
        all_crs = all_crs.filter(holiday_date__lte=to_date)
    if selected_status in CRRequest.Status.values:
        all_crs = all_crs.filter(status=selected_status)
    else:
        selected_status = ""

    employees = User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
    shifts = Shift.objects.all()
    has_filters = any([emp_id, shift_id, selected_status, selected_month, from_date, to_date])
    all_crs_page, page_query = paginate_queryset(request, all_crs, param_name="page", per_page=50)
    return render(
        request,
        "portal/admin/cr_manage.html",
        {
            "pending_crs": pending_crs,
            "all_crs": all_crs,
            "all_crs_page": all_crs_page,
            "page_query": page_query,
            "employees": employees,
            "shifts": shifts,
            "status_choices": CRRequest.Status.choices,
            "selected_employee": str(emp_id) if emp_id else "",
            "selected_shift": str(shift_id) if shift_id else "",
            "selected_status": selected_status,
            "selected_month": selected_month,
            "from_date": from_date.isoformat() if from_date else "",
            "to_date": to_date.isoformat() if to_date else "",
            "has_filters": has_filters,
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

    emp_id = parse_int(request.GET.get("employee"))
    selected_status = (request.GET.get("status") or "").strip()
    selected_month = parse_month_str(request.GET.get("month"))
    from_date = parse_iso_date(request.GET.get("from_date"))
    to_date = parse_iso_date(request.GET.get("to_date"))

    if emp_id is not None:
        pending_redemptions = pending_redemptions.filter(employee_id=emp_id)
        all_redemptions = all_redemptions.filter(employee_id=emp_id)
    if selected_month:
        pending_redemptions = pending_redemptions.filter(redeem_month=selected_month)
        all_redemptions = all_redemptions.filter(redeem_month=selected_month)
    if from_date is not None:
        pending_redemptions = pending_redemptions.filter(to_date__gte=from_date)
        all_redemptions = all_redemptions.filter(to_date__gte=from_date)
    if to_date is not None:
        pending_redemptions = pending_redemptions.filter(from_date__lte=to_date)
        all_redemptions = all_redemptions.filter(from_date__lte=to_date)
    if selected_status in CRRedemption.Status.values:
        all_redemptions = all_redemptions.filter(status=selected_status)
    else:
        selected_status = ""

    employees = User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
    has_filters = any([emp_id, selected_status, selected_month, from_date, to_date])
    all_redemptions_page, page_query = paginate_queryset(
        request, all_redemptions, param_name="page", per_page=50
    )
    return render(
        request,
        "portal/admin/cr_redemption_manage.html",
        {
            "pending_redemptions": pending_redemptions,
            "all_redemptions": all_redemptions,
            "all_redemptions_page": all_redemptions_page,
            "page_query": page_query,
            "employees": employees,
            "status_choices": CRRedemption.Status.choices,
            "selected_employee": str(emp_id) if emp_id else "",
            "selected_status": selected_status,
            "selected_month": selected_month,
            "from_date": from_date.isoformat() if from_date else "",
            "to_date": to_date.isoformat() if to_date else "",
            "has_filters": has_filters,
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

    emp_id = parse_int(request.GET.get("employee"))
    selected_leave_type = (request.GET.get("leave_type") or "").strip()
    selected_status = (request.GET.get("status") or "").strip()
    from_date = parse_iso_date(request.GET.get("from_date"))
    to_date = parse_iso_date(request.GET.get("to_date"))

    if emp_id is not None:
        pending_leaves = pending_leaves.filter(employee_id=emp_id)
        all_leaves = all_leaves.filter(employee_id=emp_id)
    if selected_leave_type in LeaveRequest.LeaveType.values:
        pending_leaves = pending_leaves.filter(leave_type=selected_leave_type)
        all_leaves = all_leaves.filter(leave_type=selected_leave_type)
    else:
        selected_leave_type = ""
    if from_date is not None:
        pending_leaves = pending_leaves.filter(to_date__gte=from_date)
        all_leaves = all_leaves.filter(to_date__gte=from_date)
    if to_date is not None:
        pending_leaves = pending_leaves.filter(from_date__lte=to_date)
        all_leaves = all_leaves.filter(from_date__lte=to_date)
    if selected_status in LeaveRequest.Status.values:
        all_leaves = all_leaves.filter(status=selected_status)
    else:
        selected_status = ""

    employees = User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
    has_filters = any([emp_id, selected_leave_type, selected_status, from_date, to_date])
    all_leaves_page, page_query = paginate_queryset(
        request, all_leaves, param_name="page", per_page=50
    )
    return render(
        request,
        "portal/admin/leave_manage.html",
        {
            "pending_leaves": pending_leaves,
            "all_leaves": all_leaves,
            "all_leaves_page": all_leaves_page,
            "page_query": page_query,
            "employees": employees,
            "leave_type_choices": LeaveRequest.LeaveType.choices,
            "status_choices": LeaveRequest.Status.choices,
            "selected_employee": str(emp_id) if emp_id else "",
            "selected_leave_type": selected_leave_type,
            "selected_status": selected_status,
            "from_date": from_date.isoformat() if from_date else "",
            "to_date": to_date.isoformat() if to_date else "",
            "has_filters": has_filters,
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

    q = (request.GET.get("q") or "").strip()
    selected_month = parse_month_str(request.GET.get("month"))
    source_file_id = parse_int(request.GET.get("source_file"))

    if q:
        holidays = holidays.filter(holiday_name__icontains=q)
    bounds = month_date_bounds(selected_month)
    if bounds:
        holidays = holidays.filter(holiday_date__gte=bounds[0], holiday_date__lte=bounds[1])
    if source_file_id is not None:
        holidays = holidays.filter(source_file_id=source_file_id)

    has_filters = any([q, selected_month, source_file_id])
    return render(
        request,
        "portal/admin/holidays_manage.html",
        {
            "upload_form": upload_form,
            "holiday_form": holiday_form,
            "holiday_files": holiday_files,
            "holidays": holidays,
            "q": q,
            "selected_month": selected_month,
            "selected_source_file": str(source_file_id) if source_file_id else "",
            "has_filters": has_filters,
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

    emp_id = parse_int(request.GET.get("employee"))
    selected_status = (request.GET.get("status") or "").strip()
    selected_month = parse_month_str(request.GET.get("month"))
    from_date = parse_iso_date(request.GET.get("from_date"))
    to_date = parse_iso_date(request.GET.get("to_date"))

    if emp_id is not None:
        pending_night_allowances = pending_night_allowances.filter(employee_id=emp_id)
        all_night_allowances = all_night_allowances.filter(employee_id=emp_id)
    if selected_month:
        pending_night_allowances = pending_night_allowances.filter(night_month=selected_month)
        all_night_allowances = all_night_allowances.filter(night_month=selected_month)
    if from_date is not None:
        pending_night_allowances = pending_night_allowances.filter(night_date__gte=from_date)
        all_night_allowances = all_night_allowances.filter(night_date__gte=from_date)
    if to_date is not None:
        pending_night_allowances = pending_night_allowances.filter(night_date__lte=to_date)
        all_night_allowances = all_night_allowances.filter(night_date__lte=to_date)
    if selected_status in NightAllowanceRequest.Status.values:
        all_night_allowances = all_night_allowances.filter(status=selected_status)
    else:
        selected_status = ""

    employees = User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
    has_filters = any([emp_id, selected_status, selected_month, from_date, to_date])
    all_na_page, page_query = paginate_queryset(
        request, all_night_allowances, param_name="page", per_page=50
    )
    return render(
        request,
        "portal/admin/night_allowance_manage.html",
        {
            "pending_night_allowances": pending_night_allowances,
            "all_night_allowances": all_night_allowances,
            "all_night_allowances_page": all_na_page,
            "page_query": page_query,
            "employees": employees,
            "status_choices": NightAllowanceRequest.Status.choices,
            "selected_employee": str(emp_id) if emp_id else "",
            "selected_status": selected_status,
            "selected_month": selected_month,
            "from_date": from_date.isoformat() if from_date else "",
            "to_date": to_date.isoformat() if to_date else "",
            "has_filters": has_filters,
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
