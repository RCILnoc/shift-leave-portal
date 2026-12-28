from django.contrib import admin

from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("shift_code", "shift_name", "in_time", "out_time")


@admin.register(HolidayFile)
class HolidayFileAdmin(admin.ModelAdmin):
    list_display = ("file_name", "uploaded_by", "uploaded_at")
    exclude = ("file_data",)

    def get_queryset(self, request):
        return super().get_queryset(request).defer("file_data")


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("holiday_date", "holiday_name", "source_file")
    list_filter = ("source_file",)


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("employee", "att_date", "shift", "in_time", "out_time", "status", "marked_at")
    list_filter = ("shift", "att_date")


@admin.register(CRRequest)
class CRRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "holiday_date",
        "holiday_month",
        "shift",
        "status",
        "credited_month",
        "decided_at",
    )
    list_filter = ("status", "holiday_month")


@admin.register(CRRedemption)
class CRRedemptionAdmin(admin.ModelAdmin):
    list_display = ("employee", "cr_request", "redeem_month", "from_date", "to_date", "status", "decided_at")
    list_filter = ("status", "redeem_month")


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "leave_type", "from_date", "to_date", "status", "decided_at")
    list_filter = ("status", "leave_type")


@admin.register(NightAllowanceRequest)
class NightAllowanceRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "night_date", "night_month", "shift", "status", "decided_at")
    list_filter = ("status", "night_month")
