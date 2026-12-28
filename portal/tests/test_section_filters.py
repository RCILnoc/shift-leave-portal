from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from portal.models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)
from portal.services import (
    decide_cr_redemption,
    decide_cr_request,
    decide_leave_request,
    decide_night_allowance_request,
)

User = get_user_model()


class AllSectionFiltersTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_flt", password="Password123!", role=User.Role.ADMIN
        )
        self.emp1 = User.objects.create_user(
            username="flt_alice",
            first_name="Alice",
            last_name="One",
            email="alice@noc.local",
            password="Password123!",
            role=User.Role.EMPLOYEE,
        )
        self.emp2 = User.objects.create_user(
            username="flt_bob",
            first_name="Bob",
            last_name="Two",
            email="bob@noc.local",
            password="Password123!",
            role=User.Role.EMPLOYEE,
        )
        self.inactive_emp = User.objects.create_user(
            username="flt_old",
            password="Password123!",
            role=User.Role.EMPLOYEE,
            is_active=False,
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.today = timezone.localdate()
        self.d1 = self.today - timedelta(days=1)
        self.d2 = self.today - timedelta(days=2)

        self.hf1 = HolidayFile.objects.create(
            file_name="cal_alpha.pdf", uploaded_by=self.admin, file_data=b"%PDF-1.4 a"
        )
        self.hf2 = HolidayFile.objects.create(
            file_name="cal_beta.pdf", uploaded_by=self.admin, file_data=b"%PDF-1.4 b"
        )
        self.h1 = Holiday.objects.create(
            holiday_date=self.d1, holiday_name="Alpha Festival", source_file=self.hf1
        )
        self.h2 = Holiday.objects.create(
            holiday_date=self.d2, holiday_name="Beta Day", source_file=self.hf2
        )

        # Attendance
        Attendance.objects.create(employee=self.emp1, att_date=self.today, shift=self.s3)
        Attendance.objects.create(employee=self.emp1, att_date=self.d1, shift=self.s1)
        Attendance.objects.create(employee=self.emp2, att_date=self.d2, shift=self.s3)

        # CR Requests
        cr1 = CRRequest.objects.create(
            employee=self.emp1,
            holiday_date=self.d1,
            holiday_month=self.d1.strftime("%Y-%m"),
            shift=self.s1,
        )
        self.cr1 = decide_cr_request(cr1.pk, "approve", "Credited")
        self.cr2 = CRRequest.objects.create(
            employee=self.emp2,
            holiday_date=self.d2,
            holiday_month=self.d2.strftime("%Y-%m"),
            shift=self.s3,
        )

        # CR Redemption
        red1 = CRRedemption.objects.create(
            employee=self.emp1,
            cr_request=self.cr1,
            redeem_month=self.cr1.credited_month,
            from_date=self.today + timedelta(days=4),
            to_date=self.today + timedelta(days=4),
        )
        self.red1 = decide_cr_redemption(red1.pk, "approve", "Redeemed")

        # Leaves
        lv1 = LeaveRequest.objects.create(
            employee=self.emp1,
            leave_type=LeaveRequest.LeaveType.CL,
            from_date=self.today + timedelta(days=8),
            to_date=self.today + timedelta(days=8),
        )
        self.lv1 = decide_leave_request(lv1.pk, "approve", "OK")
        self.lv2 = LeaveRequest.objects.create(
            employee=self.emp2,
            leave_type=LeaveRequest.LeaveType.MEDICAL_LEAVE,
            from_date=self.today + timedelta(days=12),
            to_date=self.today + timedelta(days=13),
        )

        # Night Allowances
        na1 = NightAllowanceRequest.objects.create(
            employee=self.emp1,
            night_date=self.today,
            night_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        self.na1 = decide_night_allowance_request(na1.pk, "approve", "Approved NA")
        self.na2 = NightAllowanceRequest.objects.create(
            employee=self.emp2,
            night_date=self.d2,
            night_month=self.d2.strftime("%Y-%m"),
            shift=self.s3,
        )

    def test_admin_section_filters(self):
        self.client.login(username="admin_flt", password="Password123!")

        # 1. Admin CR Requests
        resp_cr = self.client.get(
            reverse("portal:admin_cr_manage"),
            {"employee": self.emp2.pk, "status": "PENDING", "shift": self.s3.pk},
        )
        self.assertEqual(resp_cr.status_code, 200)
        self.assertEqual(resp_cr.context["all_crs"].count(), 1)
        self.assertEqual(resp_cr.context["pending_crs"].count(), 1)

        # 2. Admin CR Redemptions
        resp_red = self.client.get(
            reverse("portal:admin_cr_redemption_manage"),
            {"employee": self.emp1.pk, "status": "REDEEMED", "month": self.cr1.credited_month},
        )
        self.assertEqual(resp_red.status_code, 200)
        self.assertEqual(resp_red.context["all_redemptions"].count(), 1)
        self.assertEqual(resp_red.context["pending_redemptions"].count(), 0)

        # 3. Admin Leave Requests
        resp_lv = self.client.get(
            reverse("portal:admin_leave_manage"),
            {"leave_type": LeaveRequest.LeaveType.MEDICAL_LEAVE, "status": "PENDING"},
        )
        self.assertEqual(resp_lv.status_code, 200)
        self.assertEqual(resp_lv.context["all_leaves"].count(), 1)
        self.assertEqual(resp_lv.context["pending_leaves"].count(), 1)

        # 4. Admin Night Allowances (with date range)
        resp_na = self.client.get(
            reverse("portal:admin_night_allowance_manage"),
            {
                "employee": self.emp1.pk,
                "status": "APPROVED",
                "from_date": self.today.isoformat(),
                "to_date": self.today.isoformat(),
            },
        )
        self.assertEqual(resp_na.status_code, 200)
        self.assertEqual(resp_na.context["all_night_allowances"].count(), 1)
        self.assertEqual(resp_na.context["pending_night_allowances"].count(), 0)

        # 5. Admin Holidays
        resp_hol = self.client.get(
            reverse("portal:admin_holidays_manage"),
            {"q": "Alpha", "source_file": self.hf1.pk},
        )
        self.assertEqual(resp_hol.status_code, 200)
        self.assertEqual(resp_hol.context["holidays"].count(), 1)

        # 6. Admin User Management
        resp_usr = self.client.get(
            reverse("portal:admin_users_manage"),
            {"q": "flt_old", "role": User.Role.EMPLOYEE, "active": "inactive"},
        )
        self.assertEqual(resp_usr.status_code, 200)
        self.assertEqual(resp_usr.context["users"].count(), 1)

        # 7. Admin Exports with Shift + Status + Leave Type filters (HTML + Excel + PDF)
        exp_resp = self.client.get(
            reverse("portal:admin_exports"),
            {"shift": self.s3.pk, "status": "PENDING", "leave_type": LeaveRequest.LeaveType.MEDICAL_LEAVE},
        )
        self.assertEqual(exp_resp.status_code, 200)
        self.assertEqual(exp_resp.context["attendances"].count(), 2)
        self.assertEqual(exp_resp.context["cr_requests"].count(), 1)
        self.assertEqual(exp_resp.context["leave_requests"].count(), 1)
        self.assertEqual(exp_resp.context["night_allowances"].count(), 1)

        exp_xlsx = self.client.get(
            reverse("portal:admin_export_download", args=["all", "excel"]),
            {"shift": self.s3.pk, "status": "PENDING"},
        )
        self.assertEqual(exp_xlsx.status_code, 200)
        wb = load_workbook(BytesIO(exp_xlsx.content))
        self.assertEqual(wb["Attendance_Shift"].max_row, 3)  # header + 2 S3 rows
        self.assertEqual(wb["Night_Allowances"].max_row, 2)  # header + 1 pending S3 NA

        exp_pdf = self.client.get(
            reverse("portal:admin_export_download", args=["all", "pdf"]),
            {"shift": self.s3.pk, "status": "PENDING"},
        )
        self.assertEqual(exp_pdf.status_code, 200)
        self.assertTrue(exp_pdf.content.startswith(b"%PDF-"))

        # 8. Admin Calendar with Shift filter
        cal_day = self.client.get(
            reverse("portal:calendar_day_details"),
            {"date": self.today.isoformat(), "shift": self.s1.pk},
        )
        self.assertEqual(cal_day.status_code, 200)
        self.assertEqual(cal_day.json()["summary"]["present_count"], 0)

        cal_day_s3 = self.client.get(
            reverse("portal:calendar_day_details"),
            {"date": self.today.isoformat(), "shift": self.s3.pk},
        )
        self.assertEqual(cal_day_s3.status_code, 200)
        self.assertEqual(cal_day_s3.json()["summary"]["present_count"], 1)

    def test_employee_and_shared_section_filters_and_invalid_params(self):
        self.client.login(username="flt_alice", password="Password123!")

        # Attendance tag=holiday and tag=night
        resp_att_hol = self.client.get(reverse("portal:employee_attendance"), {"tag": "holiday"})
        self.assertEqual(resp_att_hol.status_code, 200)
        self.assertEqual(len(resp_att_hol.context["attendance_rows"]), 1)

        resp_att_night = self.client.get(reverse("portal:employee_attendance"), {"tag": "night"})
        self.assertEqual(resp_att_night.status_code, 200)
        self.assertEqual(len(resp_att_night.context["attendance_rows"]), 1)

        # Night Allowance filter
        resp_na = self.client.get(
            reverse("portal:employee_night_allowance"),
            {"status": "APPROVED", "month": self.today.strftime("%Y-%m")},
        )
        self.assertEqual(resp_na.status_code, 200)
        self.assertEqual(resp_na.context["night_allowance_requests"].count(), 1)

        # Employee CR filter
        resp_cr = self.client.get(
            reverse("portal:employee_cr"),
            {"status": "REDEEMED", "shift": self.s1.pk},
        )
        self.assertEqual(resp_cr.status_code, 200)
        self.assertEqual(resp_cr.context["cr_requests"].count(), 1)

        # Employee CR Redemption filter
        resp_red = self.client.get(
            reverse("portal:employee_cr_redeem"),
            {"status": "REDEEMED", "month": self.cr1.credited_month},
        )
        self.assertEqual(resp_red.status_code, 200)
        self.assertEqual(resp_red.context["redemptions"].count(), 1)

        # Employee Leave filter
        resp_lv = self.client.get(
            reverse("portal:employee_leave"),
            {"leave_type": LeaveRequest.LeaveType.CL, "status": "APPROVED"},
        )
        self.assertEqual(resp_lv.status_code, 200)
        self.assertEqual(resp_lv.context["leave_requests"].count(), 1)

        # Shared Holiday Calendar filter
        resp_hol = self.client.get(reverse("portal:holidays_list"), {"q": "Beta"})
        self.assertEqual(resp_hol.status_code, 200)
        self.assertEqual(resp_hol.context["holidays"].count(), 1)

        # Invalid query params never cause 500 errors
        for url in (
            reverse("portal:employee_attendance"),
            reverse("portal:employee_night_allowance"),
            reverse("portal:employee_cr"),
            reverse("portal:employee_cr_redeem"),
            reverse("portal:employee_leave"),
            reverse("portal:holidays_list"),
            reverse("portal:calendar_view"),
        ):
            bad = self.client.get(
                url,
                {
                    "shift": "abc",
                    "month": "bad-month",
                    "from_date": "99-99-9999",
                    "to_date": "invalid",
                    "status": "NO_SUCH",
                },
            )
            self.assertEqual(bad.status_code, 200, f"Invalid params failed on {url}")
