from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Shift(models.Model):
    shift_code = models.CharField(max_length=10, unique=True)
    shift_name = models.CharField(max_length=50)
    in_time = models.TimeField()
    out_time = models.TimeField()

    class Meta:
        ordering = ["shift_code"]

    def __str__(self) -> str:
        return f"{self.shift_code} {self.shift_name} ({self.in_time:%H:%M}-{self.out_time:%H:%M})"


class HolidayFile(models.Model):
    file_name = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_holiday_files",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    file_data = models.BinaryField()

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return self.file_name


class Holiday(models.Model):
    holiday_date = models.DateField(unique=True)
    holiday_name = models.CharField(max_length=150)
    source_file = models.ForeignKey(
        HolidayFile,
        on_delete=models.PROTECT,
        related_name="holidays",
    )

    class Meta:
        ordering = ["holiday_date"]

    def __str__(self) -> str:
        return f"{self.holiday_date} - {self.holiday_name}"


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendances",
    )
    att_date = models.DateField()
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        related_name="attendances",
    )
    in_time = models.TimeField()
    out_time = models.TimeField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PRESENT,
    )
    marked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-att_date", "-marked_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "att_date"],
                name="uq_att_emp_date",
            ),
        ]
        indexes = [
            models.Index(fields=["att_date"], name="idx_att_date"),
            models.Index(fields=["shift", "att_date"], name="idx_att_shift_date"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - {self.att_date} ({self.shift.shift_code})"

    def clean_fields(self, exclude=None):
        if self.shift_id:
            self.in_time = self.shift.in_time
            self.out_time = self.shift.out_time
        self.status = self.Status.PRESENT
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        if self._state.adding and self.att_date and not getattr(self, "_allow_any_date", False):
            today = timezone.localdate()
            earliest = today - timedelta(days=4)
            if self.att_date > today:
                raise ValidationError({"att_date": "Future dates are not allowed for attendance."})
            if self.att_date < earliest:
                raise ValidationError(
                    {"att_date": "Attendance can only be marked for today or up to 4 days back."}
                )

    def save(self, *args, **kwargs):
        if self.shift_id:
            self.in_time = self.shift.in_time
            self.out_time = self.shift.out_time
        self.status = self.Status.PRESENT
        super().save(*args, **kwargs)


class CRRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CREDITED = "CREDITED", "Credited"
        REDEEMED = "REDEEMED", "Redeemed"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cr_requests",
    )
    holiday_date = models.DateField()
    holiday_month = models.CharField(max_length=7)
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        related_name="cr_requests",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    credited_month = models.CharField(max_length=7, blank=True, default="")
    admin_remark = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-holiday_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "holiday_date"],
                name="uq_cr_emp_hol_date",
            ),
        ]
        indexes = [
            models.Index(fields=["status"], name="idx_cr_status"),
            models.Index(fields=["holiday_month"], name="idx_cr_month"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - CR {self.holiday_date} ({self.status})"

    def clean_fields(self, exclude=None):
        if self.holiday_date and not self.holiday_month:
            self.holiday_month = self.holiday_date.strftime("%Y-%m")
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        if self.holiday_date:
            expected_month = self.holiday_date.strftime("%Y-%m")
            if self.holiday_month != expected_month:
                raise ValidationError(
                    {"holiday_month": f"Holiday month must match holiday date ({expected_month})."}
                )
            if not Holiday.objects.filter(holiday_date=self.holiday_date).exists():
                raise ValidationError(
                    {"holiday_date": "Selected date is not in the declared holiday calendar."}
                )
            if self._state.adding and self.employee_id:
                has_attendance = Attendance.objects.filter(
                    employee_id=self.employee_id,
                    att_date=self.holiday_date,
                    status=Attendance.Status.PRESENT,
                ).exists()
                if not has_attendance:
                    raise ValidationError(
                        {
                            "holiday_date": (
                                "You must mark Present on this holiday date before applying for CR."
                            )
                        }
                    )

    @property
    def redeemed_month_display(self) -> str:
        for redemption in self.redemptions.all():
            if redemption.status == CRRedemption.Status.REDEEMED:
                return redemption.from_date.strftime("%Y-%m")
        return ""


class CRRedemption(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        REDEEMED = "REDEEMED", "Redeemed"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cr_redemptions",
    )
    cr_request = models.ForeignKey(
        CRRequest,
        on_delete=models.PROTECT,
        related_name="redemptions",
    )
    redeem_month = models.CharField(max_length=7)
    from_date = models.DateField()
    to_date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_remark = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"], name="idx_crred_status"),
            models.Index(fields=["redeem_month"], name="idx_crred_month"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - Redeem {self.redeem_month} on {self.from_date} ({self.status})"

    def clean_fields(self, exclude=None):
        if self.cr_request_id and not self.redeem_month:
            self.redeem_month = self.cr_request.credited_month
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        if self.from_date and self.to_date and self.from_date != self.to_date:
            raise ValidationError(
                {"to_date": "A single CR covers 1 day (From Date and To Date must match)."}
            )

        if self.cr_request_id:
            if self.employee_id and self.cr_request.employee_id != self.employee_id:
                raise ValidationError({"cr_request": "Selected CR does not belong to you."})

            if self.from_date and self.from_date <= self.cr_request.holiday_date:
                raise ValidationError(
                    {
                        "from_date": (
                            "Redemption date must be after the holiday date on which CR was earned."
                        )
                    }
                )

            if not self.cr_request.credited_month:
                raise ValidationError({"cr_request": "Selected CR does not have a credited month."})
            self.redeem_month = self.cr_request.credited_month

            if self._state.adding:
                if self.cr_request.status != CRRequest.Status.CREDITED:
                    raise ValidationError(
                        {"cr_request": "Only CREDITED CR requests can be redeemed."}
                    )
                if CRRedemption.objects.filter(
                    cr_request_id=self.cr_request_id,
                    status__in=[self.Status.PENDING, self.Status.REDEEMED],
                ).exists():
                    raise ValidationError(
                        {"cr_request": "This CR already has a pending or completed redemption."}
                    )

        if self._state.adding and self.employee_id and self.from_date and self.to_date:
            if CRRedemption.objects.filter(
                employee_id=self.employee_id,
                status__in=[self.Status.PENDING, self.Status.REDEEMED],
                from_date=self.from_date,
            ).exists():
                raise ValidationError(
                    {"from_date": "You already have a pending or redeemed CR on this date."}
                )
            if LeaveRequest.objects.filter(
                employee_id=self.employee_id,
                status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
                from_date__lte=self.to_date,
                to_date__gte=self.from_date,
            ).exists():
                raise ValidationError(
                    {"from_date": "Redemption date overlaps an existing pending or approved leave."}
                )


class LeaveRequest(models.Model):
    class LeaveType(models.TextChoices):
        CL = "CL", "CL"
        PAID_LEAVE = "PAID_LEAVE", "Paid Leave"
        MEDICAL_LEAVE = "MEDICAL_LEAVE", "Medical Leave"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="leave_requests",
    )
    leave_type = models.CharField(max_length=20, choices=LeaveType.choices)
    from_date = models.DateField()
    to_date = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_remark = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"], name="idx_lv_status"),
            models.Index(fields=["from_date"], name="idx_lv_from_date"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - {self.get_leave_type_display()} ({self.from_date} to {self.to_date})"

    @property
    def total_days(self) -> int:
        return (self.to_date - self.from_date).days + 1

    def clean(self):
        super().clean()
        if self.from_date and self.to_date:
            if self.to_date < self.from_date:
                raise ValidationError({"to_date": "To Date cannot be earlier than From Date."})

            if self._state.adding and self.employee_id:
                if LeaveRequest.objects.filter(
                    employee_id=self.employee_id,
                    status__in=[self.Status.PENDING, self.Status.APPROVED],
                    from_date__lte=self.to_date,
                    to_date__gte=self.from_date,
                ).exists():
                    raise ValidationError(
                        "Leave dates overlap an existing pending or approved leave request."
                    )
                if CRRedemption.objects.filter(
                    employee_id=self.employee_id,
                    status__in=[CRRedemption.Status.PENDING, CRRedemption.Status.REDEEMED],
                    from_date__lte=self.to_date,
                    to_date__gte=self.from_date,
                ).exists():
                    raise ValidationError(
                        "Leave dates overlap an existing pending or redeemed CR redemption."
                    )


class NightAllowanceRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="night_allowance_requests",
    )
    night_date = models.DateField()
    night_month = models.CharField(max_length=7)
    shift = models.ForeignKey(
        Shift,
        on_delete=models.PROTECT,
        related_name="night_allowance_requests",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_remark = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-night_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "night_date"],
                name="uq_na_emp_date",
            ),
        ]
        indexes = [
            models.Index(fields=["status"], name="idx_na_status"),
            models.Index(fields=["night_month"], name="idx_na_month"),
            models.Index(fields=["night_date"], name="idx_na_date"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - Night Allowance {self.night_date} ({self.status})"

    def clean_fields(self, exclude=None):
        if self.night_date and not self.night_month:
            self.night_month = self.night_date.strftime("%Y-%m")
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        if self.night_date:
            expected_month = self.night_date.strftime("%Y-%m")
            if self.night_month != expected_month:
                raise ValidationError(
                    {"night_month": f"Night month must match night date ({expected_month})."}
                )

        if self.shift_id and self.shift.shift_code != "S3":
            raise ValidationError(
                {"shift": "Night allowance is only applicable for Night shift (S3)."}
            )

        if self._state.adding and self.employee_id and self.night_date:
            has_night_attendance = Attendance.objects.filter(
                employee_id=self.employee_id,
                att_date=self.night_date,
                shift__shift_code="S3",
                status=Attendance.Status.PRESENT,
            ).exists()
            if not has_night_attendance:
                raise ValidationError(
                    {
                        "night_date": (
                            "You must mark Present on Night shift (S3) for this date "
                            "before applying for Night Allowance."
                        )
                    }
                )

