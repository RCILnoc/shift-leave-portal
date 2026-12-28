from __future__ import annotations

from datetime import date

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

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
    get_available_credited_crs,
    get_eligible_cr_holidays,
    get_eligible_night_shifts,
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


class NightAllowanceRequestForm(forms.Form):
    night_date = forms.TypedChoiceField(
        label="Night Shift Date (S3)",
        coerce=date.fromisoformat,
    )

    def __init__(self, employee, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.employee = employee
        eligible = get_eligible_night_shifts(employee)
        self.fields["night_date"].choices = [
            (
                item["night_date"].isoformat(),
                f"{item['night_date']:%Y-%m-%d} ({item['shift'].shift_code} "
                f"{item['shift'].shift_name} {item['shift'].in_time:%H:%M}-"
                f"{item['shift'].out_time:%H:%M} — Month: {item['night_month']})",
            )
            for item in eligible
        ]

    def clean(self):
        cleaned = super().clean()
        night_date = cleaned.get("night_date")
        if night_date:
            if NightAllowanceRequest.objects.filter(
                employee=self.employee, night_date=night_date
            ).exists():
                raise ValidationError(
                    {"night_date": "A Night Allowance request already exists for this date."}
                )
            attendance = (
                Attendance.objects.select_related("shift")
                .filter(
                    employee=self.employee,
                    att_date=night_date,
                    shift__shift_code="S3",
                    status=Attendance.Status.PRESENT,
                )
                .first()
            )
            if attendance is None:
                raise ValidationError(
                    {
                        "night_date": (
                            "You must mark Present on Night shift (S3) for this date "
                            "before applying for Night Allowance."
                        )
                    }
                )
            instance = NightAllowanceRequest(
                employee=self.employee,
                night_date=night_date,
                night_month=night_date.strftime("%Y-%m"),
                shift=attendance.shift,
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
    STATUS_CHOICES = [
        ("", "All Statuses"),
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("CREDITED", "Credited"),
        ("REDEEMED", "Redeemed"),
        ("REJECTED", "Rejected"),
    ]

    employee = forms.ModelChoiceField(
        label="Employee",
        queryset=User.objects.none(),
        required=False,
        empty_label="All Employees",
    )
    shift = forms.ModelChoiceField(
        label="Shift",
        queryset=Shift.objects.all(),
        required=False,
        empty_label="All Shifts",
    )
    status = forms.ChoiceField(
        label="Status",
        choices=STATUS_CHOICES,
        required=False,
    )
    leave_type = forms.ChoiceField(
        label="Leave Type",
        choices=[("", "All Leave Types"), *LeaveRequest.LeaveType.choices],
        required=False,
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


class AdminUserCreateForm(forms.Form):
    username = forms.CharField(label="Username", max_length=150)
    role = forms.ChoiceField(
        label="Role",
        choices=User.Role.choices,
        initial=User.Role.EMPLOYEE,
    )
    first_name = forms.CharField(label="First Name", max_length=150, required=False)
    last_name = forms.CharField(label="Last Name", max_length=150, required=False)
    email = forms.EmailField(label="Email", required=False)
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm Password", widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if not username:
            raise ValidationError("Username is required.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("A user with this username already exists.")
        return username

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")
        elif password1:
            try:
                validate_password(password1)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned


class AdminUserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "is_active"]

    def __init__(self, *args, acting_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.acting_user = acting_user

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        is_active = cleaned.get("is_active")

        if self.acting_user and self.instance.pk == self.acting_user.pk:
            if not is_active:
                self.add_error("is_active", "You cannot deactivate your own account.")
            if role != User.Role.ADMIN:
                self.add_error("role", "You cannot remove your own Admin role.")

        was_active_admin = (
            self.instance.role == User.Role.ADMIN and self.instance.is_active
        )
        will_be_active_admin = role == User.Role.ADMIN and bool(is_active)
        if was_active_admin and not will_be_active_admin:
            other_active_admin = (
                User.objects.filter(role=User.Role.ADMIN, is_active=True)
                .exclude(pk=self.instance.pk)
                .exists()
            )
            if not other_active_admin:
                raise ValidationError("At least one active Admin account must remain.")

        return cleaned


class AdminPasswordResetForm(forms.Form):
    new_password1 = forms.CharField(label="New Password", widget=forms.PasswordInput)
    new_password2 = forms.CharField(label="Confirm New Password", widget=forms.PasswordInput)

    def __init__(self, *args, target_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.target_user = target_user

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password1")
        p2 = cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", "Passwords do not match.")
        elif p1:
            try:
                validate_password(p1, user=self.target_user)
            except ValidationError as exc:
                self.add_error("new_password1", exc)
        return cleaned
