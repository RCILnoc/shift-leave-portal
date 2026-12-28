from __future__ import annotations

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.html import format_html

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
from .services import (
    decide_cr_redemption,
    decide_cr_request,
    decide_leave_request,
    decide_night_allowance_request,
)

admin.site.site_header = "MPLS NOC AMS"
admin.site.site_title = "MPLS NOC AMS Admin"
admin.site.index_title = "System Control Center"
admin.site.site_url = "/admin-portal/"


def _status_badge(status: str) -> str:
    return format_html(
        '<span class="adm-badge adm-badge-{}">{}</span>',
        status.lower(),
        status,
    )


def _shift_badge(shift: Shift) -> str:
    css = "night" if shift.shift_code == "S3" else "shift"
    return format_html(
        '<span class="adm-badge adm-badge-{}">{} {}</span>',
        css,
        shift.shift_code,
        shift.shift_name,
    )


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("shift_badge_col", "shift_name", "in_time", "out_time")
    search_fields = ("shift_code", "shift_name")
    ordering = ("shift_code",)

    @admin.display(description="Shift", ordering="shift_code")
    def shift_badge_col(self, obj: Shift) -> str:
        return _shift_badge(obj)


@admin.register(HolidayFile)
class HolidayFileAdmin(admin.ModelAdmin):
    list_display = ("file_name", "uploaded_by", "uploaded_at", "download_pdf_link")
    list_select_related = ("uploaded_by",)
    search_fields = ("file_name", "uploaded_by__username")
    exclude = ("file_data",)
    list_per_page = 30

    def get_queryset(self, request):
        return super().get_queryset(request).defer("file_data")

    @admin.display(description="PDF")
    def download_pdf_link(self, obj: HolidayFile) -> str:
        url = reverse("portal:holiday_file_download", args=[obj.pk])
        return format_html('<a class="adm-action-pill" href="{}">Download PDF</a>', url)


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("holiday_date", "holiday_name", "source_file")
    list_filter = ("source_file",)
    list_select_related = ("source_file",)
    search_fields = ("holiday_name", "source_file__file_name")
    date_hierarchy = "holiday_date"
    list_per_page = 30

    def get_queryset(self, request):
        return super().get_queryset(request).defer("source_file__file_data")


class AttendanceAdminForm(forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ("employee", "att_date", "shift")
        help_texts = {
            "att_date": "Admin can mark Present for any date (no 5-day restriction).",
            "shift": "In Time and Out Time are set automatically from the selected shift.",
        }

    def _post_clean(self):
        self.instance._allow_any_date = True
        self.instance.status = Attendance.Status.PRESENT
        if self.instance.shift_id:
            self.instance.in_time = self.instance.shift.in_time
            self.instance.out_time = self.instance.shift.out_time
        super()._post_clean()


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    form = AttendanceAdminForm
    list_display = (
        "employee",
        "att_date",
        "shift_badge_col",
        "in_time",
        "out_time",
        "status_badge_col",
        "marked_at",
    )
    list_filter = ("shift", "att_date")
    list_select_related = ("employee", "shift")
    search_fields = ("employee__username", "employee__first_name", "employee__last_name")
    date_hierarchy = "att_date"
    list_per_page = 30
    readonly_fields = ("in_time", "out_time", "status", "marked_at")

    def get_fields(self, request, obj=None):
        if obj is None:
            return ("employee", "att_date", "shift")
        return ("employee", "att_date", "shift", "in_time", "out_time", "status", "marked_at")

    @admin.display(description="Shift", ordering="shift__shift_code")
    def shift_badge_col(self, obj: Attendance) -> str:
        return _shift_badge(obj.shift)

    @admin.display(description="Status", ordering="status")
    def status_badge_col(self, obj: Attendance) -> str:
        return _status_badge(obj.status)


@admin.register(CRRequest)
class CRRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "holiday_date",
        "holiday_month",
        "shift_badge_col",
        "status_badge_col",
        "credited_month",
        "decided_at",
    )
    list_filter = ("status", "holiday_month", "shift")
    list_select_related = ("employee", "shift")
    search_fields = ("employee__username", "holiday_month", "admin_remark")
    date_hierarchy = "holiday_date"
    list_per_page = 30
    actions = ("approve_selected_crs", "reject_selected_crs")

    @admin.display(description="Shift", ordering="shift__shift_code")
    def shift_badge_col(self, obj: CRRequest) -> str:
        return _shift_badge(obj.shift)

    @admin.display(description="Status", ordering="status")
    def status_badge_col(self, obj: CRRequest) -> str:
        return _status_badge(obj.status)

    def _bulk_decide(self, request, queryset, action: str, label: str):
        updated = 0
        skipped = 0
        for obj in queryset:
            try:
                decide_cr_request(obj.pk, action, f"Bulk {label} via Django Admin")
                updated += 1
            except ValidationError:
                skipped += 1
        self.message_user(
            request,
            f"{updated} CR request(s) {label}; {skipped} skipped (already decided).",
            level=messages.SUCCESS if updated else messages.WARNING,
        )

    @admin.action(description="Approve selected pending CR requests (Credit)")
    def approve_selected_crs(self, request, queryset):
        self._bulk_decide(request, queryset, "approve", "credited")

    @admin.action(description="Reject selected pending CR requests")
    def reject_selected_crs(self, request, queryset):
        self._bulk_decide(request, queryset, "reject", "rejected")


@admin.register(CRRedemption)
class CRRedemptionAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "cr_request",
        "redeem_month",
        "from_date",
        "to_date",
        "status_badge_col",
        "decided_at",
    )
    list_filter = ("status", "redeem_month")
    list_select_related = ("employee", "cr_request")
    search_fields = ("employee__username", "redeem_month", "admin_remark")
    date_hierarchy = "from_date"
    list_per_page = 30
    actions = ("approve_selected_redemptions", "reject_selected_redemptions")

    @admin.display(description="Status", ordering="status")
    def status_badge_col(self, obj: CRRedemption) -> str:
        return _status_badge(obj.status)

    def _bulk_decide(self, request, queryset, action: str, label: str):
        updated = 0
        skipped = 0
        for obj in queryset:
            try:
                decide_cr_redemption(obj.pk, action, f"Bulk {label} via Django Admin")
                updated += 1
            except ValidationError:
                skipped += 1
        self.message_user(
            request,
            f"{updated} CR redemption(s) {label}; {skipped} skipped.",
            level=messages.SUCCESS if updated else messages.WARNING,
        )

    @admin.action(description="Approve selected pending CR redemptions")
    def approve_selected_redemptions(self, request, queryset):
        self._bulk_decide(request, queryset, "approve", "redeemed")

    @admin.action(description="Reject selected pending CR redemptions")
    def reject_selected_redemptions(self, request, queryset):
        self._bulk_decide(request, queryset, "reject", "rejected")


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "leave_type",
        "from_date",
        "to_date",
        "total_days_col",
        "status_badge_col",
        "decided_at",
    )
    list_filter = ("status", "leave_type")
    list_select_related = ("employee",)
    search_fields = ("employee__username", "admin_remark")
    date_hierarchy = "from_date"
    list_per_page = 30
    actions = ("approve_selected_leaves", "reject_selected_leaves")

    @admin.display(description="Days")
    def total_days_col(self, obj: LeaveRequest) -> int:
        return obj.total_days

    @admin.display(description="Status", ordering="status")
    def status_badge_col(self, obj: LeaveRequest) -> str:
        return _status_badge(obj.status)

    def _bulk_decide(self, request, queryset, action: str, label: str):
        updated = 0
        skipped = 0
        for obj in queryset:
            try:
                decide_leave_request(obj.pk, action, f"Bulk {label} via Django Admin")
                updated += 1
            except ValidationError:
                skipped += 1
        self.message_user(
            request,
            f"{updated} leave request(s) {label}; {skipped} skipped.",
            level=messages.SUCCESS if updated else messages.WARNING,
        )

    @admin.action(description="Approve selected pending leave requests")
    def approve_selected_leaves(self, request, queryset):
        self._bulk_decide(request, queryset, "approve", "approved")

    @admin.action(description="Reject selected pending leave requests")
    def reject_selected_leaves(self, request, queryset):
        self._bulk_decide(request, queryset, "reject", "rejected")


@admin.register(NightAllowanceRequest)
class NightAllowanceRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "night_date",
        "night_month",
        "shift_badge_col",
        "status_badge_col",
        "decided_at",
    )
    list_filter = ("status", "night_month")
    list_select_related = ("employee", "shift")
    search_fields = ("employee__username", "night_month", "admin_remark")
    date_hierarchy = "night_date"
    list_per_page = 30
    actions = ("approve_selected_night_allowances", "reject_selected_night_allowances")

    @admin.display(description="Shift", ordering="shift__shift_code")
    def shift_badge_col(self, obj: NightAllowanceRequest) -> str:
        return _shift_badge(obj.shift)

    @admin.display(description="Status", ordering="status")
    def status_badge_col(self, obj: NightAllowanceRequest) -> str:
        return _status_badge(obj.status)

    def _bulk_decide(self, request, queryset, action: str, label: str):
        updated = 0
        skipped = 0
        for obj in queryset:
            try:
                decide_night_allowance_request(obj.pk, action, f"Bulk {label} via Django Admin")
                updated += 1
            except ValidationError:
                skipped += 1
        self.message_user(
            request,
            f"{updated} Night Allowance request(s) {label}; {skipped} skipped.",
            level=messages.SUCCESS if updated else messages.WARNING,
        )

    @admin.action(description="Approve selected pending Night Allowance requests")
    def approve_selected_night_allowances(self, request, queryset):
        self._bulk_decide(request, queryset, "approve", "approved")

    @admin.action(description="Reject selected pending Night Allowance requests")
    def reject_selected_night_allowances(self, request, queryset):
        self._bulk_decide(request, queryset, "reject", "rejected")
