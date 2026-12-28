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
from .forms import ExportFilterForm
from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    LeaveRequest,
    NightAllowanceRequest,
)


def _format_filter_summary(employee, from_date, to_date) -> str:
    parts = [f"Employee: {employee.username}" if employee else "Employee: All"]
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
        },
    )


@admin_required
def admin_export_download(request, section: str, fmt: str):
    if section not in VALID_SECTIONS or fmt not in VALID_FORMATS:
        raise Http404("Invalid export section or format.")

    employee = None
    from_date = None
    to_date = None
    if request.GET:
        form = ExportFilterForm(request.GET)
        if not form.is_valid():
            return HttpResponseBadRequest("Invalid filter parameters.")
        employee = form.cleaned_data.get("employee")
        from_date = form.cleaned_data.get("from_date")
        to_date = form.cleaned_data.get("to_date")

    data = get_filtered_export_data(employee=employee, from_date=from_date, to_date=to_date)
    stamp = timezone.localdate().strftime("%Y%m%d")

    if fmt == "pdf":
        summary = _format_filter_summary(employee, from_date, to_date)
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
