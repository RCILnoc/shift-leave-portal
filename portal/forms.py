from __future__ import annotations

from datetime import date

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    Shift,
)
from .services import (
    get_available_credited_crs,
    get_eligible_cr_holidays,
    get_selectable_attendance_dates,
)

User = get_user_model()


class AttendanceForm(forms.Form):
    att_date = forms.TypedChoiceField(
        label="Attendance Date",
        coerce=date.fromisoformat,
    )
    shift = forms.ModelChoiceField(
        label="Shift",
        queryset=Shift.objects.all(),
        empty_label=None,
    )

    def __init__(self, employee, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        dates = get_selectable_attendance_dates()
        self.fields["att_date"].choices = [
            (d.isoformat(), d.strftime("%Y-%m-%d (%A)")) for d in dates
        ]

    def clean(self):
        cleaned = super().clean()
        att_date = cleaned.get("att_date")
        shift = cleaned.get("shift")
        if att_date and shift:
            if Attendance.objects.filter(employee=self.employee, att_date=att_date).exists():
                raise ValidationError("Attendance is already marked for this date.")
            instance = Attendance(
                employee=self.employee,
                att_date=att_date,
                shift=shift,
                in_time=shift.in_time,
                out_time=shift.out_time,
                status=Attendance.Status.PRESENT,
            )
            instance.clean()
        return cleaned


class CRRequestForm(forms.Form):
    holiday_date = forms.TypedChoiceField(
        label="Holiday Date",
        coerce=date.fromisoformat,
    )
    holiday_month = forms.CharField(
        label="Holiday Month (YYYY-MM)",
        max_length=7,
        required=False,
        help_text="Auto-derived from holiday date if left blank.",
    )
    shift = forms.ModelChoiceField(
        label="Shift Worked",
        queryset=Shift.objects.all(),
        empty_label=None,
    )

    def __init__(self, employee, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        eligible = get_eligible_cr_holidays(employee)
        self.fields["holiday_date"].choices = [
            (
                item["holiday"].holiday_date.isoformat(),
                f"{item['holiday'].holiday_date:%Y-%m-%d} - {item['holiday'].holiday_name} "
                f"(Month: {item['holiday_month']})",
            )
            for item in eligible
        ]
        if eligible and not self.is_bound:
            self.fields["holiday_month"].initial = eligible[0]["holiday_month"]
            self.fields["shift"].initial = eligible[0]["attendance"].shift_id

    def clean(self):
        cleaned = super().clean()
        holiday_date = cleaned.get("holiday_date")
        holiday_month = (cleaned.get("holiday_month") or "").strip()
        shift = cleaned.get("shift")
        if holiday_date and shift:
            expected_month = holiday_date.strftime("%Y-%m")
            if holiday_month and holiday_month != expected_month:
                self.add_error(
                    "holiday_month",
                    f"Holiday month must match holiday date ({expected_month}).",
                )
            else:
                cleaned["holiday_month"] = expected_month
                instance = CRRequest(
                    employee=self.employee,
                    holiday_date=holiday_date,
                    holiday_month=expected_month,
                    shift=shift,
                )
                instance.clean()
        return cleaned


class CRCreditChoiceField(forms.ModelChoiceField):
    def __init__(self, *args, holiday_names: dict[date, str] | None = None, **kwargs):
        self.holiday_names = holiday_names or {}
        super().__init__(*args, **kwargs)

    def label_from_instance(self, obj: CRRequest) -> str:
        holiday_name = self.holiday_names.get(obj.holiday_date, "Holiday")
        return f"{obj.credited_month} — {obj.holiday_date:%Y-%m-%d} ({holiday_name})"


class CRRedemptionForm(forms.Form):
    cr_request = CRCreditChoiceField(
        label="Credited Month / CR",
        queryset=CRRequest.objects.none(),
    )
    from_date = forms.DateField(
        label="From Date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    to_date = forms.DateField(
        label="To Date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, employee, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        qs = get_available_credited_crs(employee)
        holiday_dates = list(qs.values_list("holiday_date", flat=True))
        holiday_names = dict(
            Holiday.objects.filter(holiday_date__in=holiday_dates).values_list(
                "holiday_date", "holiday_name"
            )
        )
        self.fields["cr_request"].queryset = qs
        self.fields["cr_request"].holiday_names = holiday_names

    def clean(self):
        cleaned = super().clean()
        cr_request = cleaned.get("cr_request")
        from_date = cleaned.get("from_date")
        to_date = cleaned.get("to_date")
        if cr_request and from_date and to_date:
            instance = CRRedemption(
                employee=self.employee,
                cr_request=cr_request,
                redeem_month=cr_request.credited_month,
                from_date=from_date,
                to_date=to_date,
            )
            instance.clean()
        return cleaned


class LeaveRequestForm(forms.Form):
    leave_type = forms.ChoiceField(
        label="Leave Type",
        choices=LeaveRequest.LeaveType.choices,
    )
    from_date = forms.DateField(
        label="From Date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    to_date = forms.DateField(
        label="To Date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, employee, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee

    def clean(self):
        cleaned = super().clean()
        leave_type = cleaned.get("leave_type")
        from_date = cleaned.get("from_date")
        to_date = cleaned.get("to_date")
        if leave_type and from_date and to_date:
            instance = LeaveRequest(
                employee=self.employee,
                leave_type=leave_type,
                from_date=from_date,
                to_date=to_date,
            )
            instance.clean()
        return cleaned


class HolidayFileUploadForm(forms.Form):
    pdf_file = forms.FileField(label="Holiday Calendar PDF")

    def clean_pdf_file(self):
        uploaded = self.cleaned_data["pdf_file"]
        if not uploaded.name.lower().endswith(".pdf"):
            raise ValidationError("Only PDF files (.pdf) are allowed.")

        max_bytes = settings.MAX_HOLIDAY_PDF_MB * 1024 * 1024
        if uploaded.size == 0:
            raise ValidationError("Uploaded PDF file is empty.")
        if uploaded.size > max_bytes:
            raise ValidationError(
                f"PDF file exceeds maximum allowed size of {settings.MAX_HOLIDAY_PDF_MB} MB."
            )

        header = uploaded.read(5)
        uploaded.seek(0)
        if header != b"%PDF-":
            raise ValidationError("Uploaded file is not a valid PDF document.")

        return uploaded


class HolidayForm(forms.ModelForm):
    class Meta:
        model = Holiday
        fields = ["holiday_date", "holiday_name", "source_file"]
        widgets = {
            "holiday_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["source_file"].queryset = HolidayFile.objects.defer("file_data")


class AdminDecisionForm(forms.Form):
    action = forms.ChoiceField(
        choices=[("approve", "Approve"), ("reject", "Reject")],
    )
    admin_remark = forms.CharField(
        label="Admin Remark",
        required=False,
        widget=forms.TextInput(),
    )


class ExportFilterForm(forms.Form):
    employee = forms.ModelChoiceField(
        label="Employee",
        queryset=User.objects.none(),
        required=False,
        empty_label="All Employees",
    )
    from_date = forms.DateField(
        label="From Date",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    to_date = forms.DateField(
        label="To Date",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = User.objects.filter(
            role=User.Role.EMPLOYEE
        ).order_by("username")

    def clean(self):
        cleaned = super().clean()
        from_date = cleaned.get("from_date")
        to_date = cleaned.get("to_date")
        if from_date and to_date and to_date < from_date:
            self.add_error("to_date", "To Date cannot be earlier than From Date.")
        return cleaned
