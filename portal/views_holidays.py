from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from .filters import month_date_bounds, parse_int, parse_month_str
from .models import Holiday, HolidayFile
from .services import sanitize_download_filename


@login_required
def holidays_list(request):
    holidays = Holiday.objects.select_related("source_file").defer("source_file__file_data")
    holiday_files = HolidayFile.objects.select_related("uploaded_by").defer("file_data")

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

    return render(
        request,
        "portal/holidays_list.html",
        {
            "holidays": holidays,
            "holiday_files": holiday_files,
            "q": q,
            "selected_month": selected_month,
            "selected_source_file": str(source_file_id) if source_file_id else "",
            "has_filters": any([q, selected_month, source_file_id]),
        },
    )


@login_required
def holiday_file_download(request, file_id: int):
    holiday_file = get_object_or_404(HolidayFile, pk=file_id)
    safe_name = sanitize_download_filename(holiday_file.file_name)
    response = HttpResponse(bytes(holiday_file.file_data), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return response
