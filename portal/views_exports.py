from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone

from accounts.decorators import admin_required

from .exports import (
    VALID_FORMATS,
    VALID_SECTIONS,
    generate_export_excel,
    generate_export_pdf,
    get_filtered_export_data,
)
from .filters import paginate_queryset
from .forms import ExportFilterForm
from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    LeaveRequest,
    NightAllowanceRequest,
)


def _format_filter_summary(
    employee,
    from_date,
    to_date,
    shift=None,
    status: str = "",
    leave_type: str = "",
) -> str:
    parts = [f"Employee: {employee.username}" if employee else "Employee: All"]
    if shift:
        parts.append(f"Shift: {shift.shift_code}")
    if status:
        parts.append(f"Status: {status}")
    if leave_type:
        parts.append(f"Leave Type: {leave_type}")
    if from_date:
        parts.append(f"From: {from_date:%Y-%m-%d}")
    if to_date:
        parts.append(f"To: {to_date:%Y-%m-%d}")
    return ", ".join(parts)


@admin_required
def admin_exports(request):
    has_filters = bool(request.GET)
    form = ExportFilterForm(request.GET if has_filters else None)

    if not has_filters:
        data = get_filtered_export_data()
    elif form.is_valid():
        data = get_filtered_export_data(
            employee=form.cleaned_data.get("employee"),
            from_date=form.cleaned_data.get("from_date"),
            to_date=form.cleaned_data.get("to_date"),
            shift=form.cleaned_data.get("shift"),
            status=form.cleaned_data.get("status") or "",
            leave_type=form.cleaned_data.get("leave_type") or "",
        )
    else:
        data = {
            "attendances": Attendance.objects.none(),
            "cr_requests": CRRequest.objects.none(),
            "cr_redemptions": CRRedemption.objects.none(),
            "leave_requests": LeaveRequest.objects.none(),
            "night_allowances": NightAllowanceRequest.objects.none(),
            "employee_summary": [],
            "employee_summary_totals": {},
        }

    att_page, att_q = paginate_queryset(request, data["attendances"], param_name="att_page", per_page=50)
    cr_page, cr_q = paginate_queryset(request, data["cr_requests"], param_name="cr_page", per_page=50)
    red_page, red_q = paginate_queryset(request, data["cr_redemptions"], param_name="red_page", per_page=50)
    lv_page, lv_q = paginate_queryset(request, data["leave_requests"], param_name="lv_page", per_page=50)
    na_page, na_q = paginate_queryset(request, data["night_allowances"], param_name="na_page", per_page=50)

    return render(
        request,
        "portal/admin/exports.html",
        {
            "form": form,
            "filter_query": request.GET.urlencode(),
            "employee_summary": data["employee_summary"],
            "employee_summary_totals": data["employee_summary_totals"],
            "attendances": data["attendances"],
            "cr_requests": data["cr_requests"],
            "cr_redemptions": data["cr_redemptions"],
            "leave_requests": data["leave_requests"],
            "night_allowances": data["night_allowances"],
            "attendances_page": att_page,
            "attendances_page_query": att_q,
            "cr_requests_page": cr_page,
            "cr_requests_page_query": cr_q,
            "cr_redemptions_page": red_page,
            "cr_redemptions_page_query": red_q,
            "leave_requests_page": lv_page,
            "leave_requests_page_query": lv_q,
            "night_allowances_page": na_page,
            "night_allowances_page_query": na_q,
        },
    )


@admin_required
def admin_export_download(request, section: str, fmt: str):
    if section not in VALID_SECTIONS or fmt not in VALID_FORMATS:
        raise Http404("Invalid export section or format.")

    employee = None
    from_date = None
    to_date = None
    shift = None
    status = ""
    leave_type = ""
    if request.GET:
        form = ExportFilterForm(request.GET)
        if not form.is_valid():
            return HttpResponseBadRequest("Invalid filter parameters.")
        employee = form.cleaned_data.get("employee")
        from_date = form.cleaned_data.get("from_date")
        to_date = form.cleaned_data.get("to_date")
        shift = form.cleaned_data.get("shift")
        status = form.cleaned_data.get("status") or ""
        leave_type = form.cleaned_data.get("leave_type") or ""

    data = get_filtered_export_data(
        employee=employee,
        from_date=from_date,
        to_date=to_date,
        shift=shift,
        status=status,
        leave_type=leave_type,
    )
    stamp = timezone.localdate().strftime("%Y%m%d")

    if fmt == "pdf":
        summary = _format_filter_summary(
            employee, from_date, to_date, shift=shift, status=status, leave_type=leave_type
        )
        pdf_bytes = generate_export_pdf(section=section, data=data, filter_summary=summary)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="mpls_noc_{section}_report_{stamp}.pdf"'
        )
        return response

    xlsx_bytes = generate_export_excel(section=section, data=data)
    response = HttpResponse(
        xlsx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="mpls_noc_{section}_report_{stamp}.xlsx"'
    )
    return response
