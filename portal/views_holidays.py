from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from .models import Holiday, HolidayFile
from .services import sanitize_download_filename


@login_required
def holidays_list(request):
    holidays = Holiday.objects.select_related("source_file").defer("source_file__file_data")
    holiday_files = HolidayFile.objects.select_related("uploaded_by").defer("file_data")
    return render(
        request,
        "portal/holidays_list.html",
        {
            "holidays": holidays,
            "holiday_files": holiday_files,
        },
    )


@login_required
def holiday_file_download(request, file_id: int):
    holiday_file = get_object_or_404(HolidayFile, pk=file_id)
    safe_name = sanitize_download_filename(holiday_file.file_name)
    response = HttpResponse(bytes(holiday_file.file_data), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return response
