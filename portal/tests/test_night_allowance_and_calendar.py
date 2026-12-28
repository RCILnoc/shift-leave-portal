from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from portal.models import (
    Attendance,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)

User = get_user_model()


class NightAllowanceWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_na", password="Password123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_na", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.hf = HolidayFile.objects.create(
            file_name="cal_na.pdf",
            uploaded_by=self.admin,
            file_data=b"%PDF-1.4 cal",
        )

    def test_night_allowance_model_rules_and_uniqueness(self):
        today = timezone.localdate()

        # Without attendance -> rejected
        with self.assertRaises(ValidationError):
            NightAllowanceRequest(
                employee=self.emp,
                night_date=today,
                shift=self.s3,
            ).full_clean()

        # Non-S3 shift -> rejected
        Attendance.objects.create(employee=self.emp, att_date=today, shift=self.s1)
        with self.assertRaises(ValidationError):
            NightAllowanceRequest(
                employee=self.emp,
                night_date=today,
                shift=self.s1,
            ).full_clean()

        # S3 Night attendance -> allowed
        d1 = today - timedelta(days=1)
        Attendance.objects.create(employee=self.emp, att_date=d1, shift=self.s3)
        req = NightAllowanceRequest(employee=self.emp, night_date=d1, shift=self.s3)
        req.full_clean()
        req.save()
        self.assertEqual(req.night_month, d1.strftime("%Y-%m"))
        self.assertEqual(req.status, NightAllowanceRequest.Status.PENDING)

        # Mismatched month rejected
        with self.assertRaises(ValidationError):
            NightAllowanceRequest(
                employee=self.emp,
                night_date=d1,
                night_month="1999-01",
                shift=self.s3,
            ).full_clean()

        # Duplicate blocked by DB unique constraint
        with self.assertRaises(IntegrityError):
            NightAllowanceRequest.objects.create(
                employee=self.emp,
                night_date=d1,
                night_month=d1.strftime("%Y-%m"),
                shift=self.s3,
            )

    def test_employee_single_and_bulk_night_allowance_and_holiday_coexistence(self):
        today = timezone.localdate()
        d1 = today - timedelta(days=1)
        d2 = today - timedelta(days=2)

        # Make today a declared holiday AND work S3 Night -> eligible for BOTH CR & Night Allowance
        Holiday.objects.create(
            holiday_date=today, holiday_name="Night Holiday", source_file=self.hf
        )
        self.client.login(username="emp_na", password="Password123!")

        att_url = reverse("portal:employee_attendance")
        resp = self.client.post(att_url, {"att_date": today.isoformat(), "shift": self.s3.pk})
        self.assertRedirects(resp, att_url)

        att_page = self.client.get(att_url)
        self.assertContains(att_page, "Eligible for CR")
        self.assertContains(att_page, "Eligible for Night Allowance")

        # Mark two more S3 Night dates
        Attendance.objects.create(employee=self.emp, att_date=d1, shift=self.s3)
        Attendance.objects.create(employee=self.emp, att_date=d2, shift=self.s3)

        # Single apply for today
        na_url = reverse("portal:employee_night_allowance")
        resp_single = self.client.post(na_url, {"night_date": today.isoformat()})
        self.assertRedirects(resp_single, na_url)
        self.assertEqual(NightAllowanceRequest.objects.filter(employee=self.emp).count(), 1)

        # Duplicate single apply rejected
        resp_dup = self.client.post(na_url, {"night_date": today.isoformat()})
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(NightAllowanceRequest.objects.filter(employee=self.emp).count(), 1)

        # Apply all remaining eligible night shifts (d1 & d2)
        resp_bulk = self.client.post(na_url, {"apply_all": "1"})
        self.assertRedirects(resp_bulk, na_url)
        self.assertEqual(NightAllowanceRequest.objects.filter(employee=self.emp).count(), 3)

        # Can still apply for CR on the same holiday date
        cr_resp = self.client.post(
            reverse("portal:employee_cr"),
            {
                "holiday_date": today.isoformat(),
                "holiday_month": today.strftime("%Y-%m"),
                "shift": self.s3.pk,
            },
        )
        self.assertRedirects(cr_resp, reverse("portal:employee_cr"))
        self.assertEqual(CRRequest.objects.filter(employee=self.emp, holiday_date=today).count(), 1)


class CalendarViewTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_cal", password="Password123!", role=User.Role.ADMIN
        )
        self.emp1 = User.objects.create_user(
            username="cal_alice", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.emp2 = User.objects.create_user(
            username="cal_bob", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.today = timezone.localdate()
        self.hf = HolidayFile.objects.create(
            file_name="cal_hol.pdf", uploaded_by=self.admin, file_data=b"%PDF-1.4 cal"
        )
        Holiday.objects.create(
            holiday_date=self.today, holiday_name="Calendar Holiday", source_file=self.hf
        )
        Attendance.objects.create(employee=self.emp1, att_date=self.today, shift=self.s3)
        Attendance.objects.create(employee=self.emp2, att_date=self.today, shift=self.s1)
        NightAllowanceRequest.objects.create(
            employee=self.emp1,
            night_date=self.today,
            night_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        LeaveRequest.objects.create(
            employee=self.emp2,
            leave_type=LeaveRequest.LeaveType.CL,
            from_date=self.today,
            to_date=self.today,
        )

    def test_employee_calendar_isolation_and_day_details(self):
        self.client.login(username="cal_alice", password="Password123!")

        # Attempt to pass bob's employee pk -> strictly ignored
        resp = self.client.get(
            reverse("portal:calendar_view"),
            {"month": self.today.strftime("%Y-%m"), "employee": self.emp2.pk},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "S3 Night")
        self.assertContains(resp, "NA: PENDING")
        self.assertNotContains(resp, "cal_bob")

        # Day details JSON also enforces strict employee isolation
        day_resp = self.client.get(
            reverse("portal:calendar_day_details"),
            {"date": self.today.isoformat(), "employee": self.emp2.pk},
        )
        self.assertEqual(day_resp.status_code, 200)
        data = day_resp.json()
        self.assertEqual(data["employee_name"], "cal_alice")
        self.assertEqual(len(data["attendances"]), 1)
        self.assertEqual(data["attendances"][0]["employee"], "cal_alice")
        self.assertEqual(len(data["night_allowances"]), 1)
        self.assertEqual(len(data["leaves"]), 0)

        # Invalid date returns 400
        bad_resp = self.client.get(
            reverse("portal:calendar_day_details"), {"date": "not-a-date"}
        )
        self.assertEqual(bad_resp.status_code, 400)

    def test_admin_calendar_team_overview_and_employee_filter(self):
        self.client.login(username="admin_cal", password="Password123!")

        # Team Overview
        team_resp = self.client.get(
            reverse("portal:calendar_view"), {"month": self.today.strftime("%Y-%m")}
        )
        self.assertEqual(team_resp.status_code, 200)
        self.assertContains(team_resp, "Team Overview")
        self.assertContains(team_resp, "Present: 2")
        self.assertContains(team_resp, "Night: 1")

        # Team Day Details returns both employees
        team_day = self.client.get(
            reverse("portal:calendar_day_details"), {"date": self.today.isoformat()}
        )
        self.assertEqual(team_day.status_code, 200)
        payload = team_day.json()
        self.assertEqual(payload["mode"], "team")
        self.assertEqual(payload["summary"]["present_count"], 2)
        self.assertEqual(payload["summary"]["s3_count"], 1)
        self.assertEqual(payload["summary"]["leave_count"], 1)

        # Admin filtered to cal_bob
        bob_day = self.client.get(
            reverse("portal:calendar_day_details"),
            {"date": self.today.isoformat(), "employee": self.emp2.pk},
        )
        self.assertEqual(bob_day.status_code, 200)
        bob_data = bob_day.json()
        self.assertEqual(bob_data["mode"], "employee")
        self.assertEqual(bob_data["employee_name"], "cal_bob")
        self.assertEqual(len(bob_data["attendances"]), 1)
        self.assertEqual(len(bob_data["leaves"]), 1)


class FiftyUserMonthlyScaleTests(TestCase):
    def test_50_users_one_month_attendance_calendar_night_allowance_and_exports(self):
        admin = User.objects.create_user(
            username="admin_scale", password="Password123!", role=User.Role.ADMIN
        )
        shifts = list(Shift.objects.order_by("shift_code"))
        s3 = Shift.objects.get(shift_code="S3")
        today = timezone.localdate()
        hf = HolidayFile.objects.create(
            file_name="scale_2026.pdf", uploaded_by=admin, file_data=b"%PDF-1.4 scale"
        )
        hol_date = today - timedelta(days=3)
        Holiday.objects.create(holiday_date=hol_date, holiday_name="Scale Day", source_file=hf)

        # Create 50 employees
        employees = []
        for idx in range(1, 51):
            u = User(username=f"scale_emp{idx:02d}", role=User.Role.EMPLOYEE)
            u.set_password("Password123!")
            employees.append(u)
        User.objects.bulk_create(employees)
        employees = list(User.objects.filter(role=User.Role.EMPLOYEE).order_by("username"))
        self.assertEqual(len(employees), 50)

        # Seed 30 days of attendance (~24 working days each = 1,200 rows)
        att_objs = []
        na_objs = []
        cr_objs = []
        leave_objs = []
        for e_idx, emp in enumerate(employees):
            for offset in range(30):
                d = today - timedelta(days=offset)
                if (offset + e_idx) % 7 == 0:
                    continue
                sh = shifts[(e_idx + offset) % 4]
                att_objs.append(
                    Attendance(
                        employee=emp,
                        att_date=d,
                        shift=sh,
                        in_time=sh.in_time,
                        out_time=sh.out_time,
                        status=Attendance.Status.PRESENT,
                    )
                )
                if sh.shift_code == "S3" and offset % 2 == 0:
                    na_objs.append(
                        NightAllowanceRequest(
                            employee=emp,
                            night_date=d,
                            night_month=d.strftime("%Y-%m"),
                            shift=s3,
                        )
                    )
                if d == hol_date and e_idx < 10:
                    cr_objs.append(
                        CRRequest(
                            employee=emp,
                            holiday_date=d,
                            holiday_month=d.strftime("%Y-%m"),
                            shift=sh,
                        )
                    )
            leave_objs.append(
                LeaveRequest(
                    employee=emp,
                    leave_type=LeaveRequest.LeaveType.CL,
                    from_date=today + timedelta(days=(e_idx % 5) + 1),
                    to_date=today + timedelta(days=(e_idx % 5) + 1),
                )
            )

        Attendance.objects.bulk_create(att_objs)
        NightAllowanceRequest.objects.bulk_create(na_objs)
        CRRequest.objects.bulk_create(cr_objs)
        LeaveRequest.objects.bulk_create(leave_objs)

        self.assertGreaterEqual(Attendance.objects.count(), 1200)
        self.assertGreater(NightAllowanceRequest.objects.count(), 100)

        # Verify Admin views + Calendar + Exports (HTML, PDF, Excel) at 50-user scale
        self.client.login(username="admin_scale", password="Password123!")

        cal_resp = self.client.get(reverse("portal:calendar_view"))
        self.assertEqual(cal_resp.status_code, 200)

        day_resp = self.client.get(
            reverse("portal:calendar_day_details"), {"date": today.isoformat()}
        )
        self.assertEqual(day_resp.status_code, 200)
        self.assertGreater(day_resp.json()["summary"]["present_count"], 35)

        na_page = self.client.get(reverse("portal:admin_night_allowance_manage"))
        self.assertEqual(na_page.status_code, 200)

        exp_html = self.client.get(reverse("portal:admin_exports"))
        self.assertEqual(exp_html.status_code, 200)
        self.assertEqual(exp_html.context["attendances"].count(), Attendance.objects.count())

        exp_xlsx = self.client.get(
            reverse("portal:admin_export_download", args=["all", "excel"])
        )
        self.assertEqual(exp_xlsx.status_code, 200)
        wb = load_workbook(BytesIO(exp_xlsx.content))
        self.assertEqual(wb["Attendance_Shift"].max_row, Attendance.objects.count() + 1)
        self.assertEqual(
            wb["Night_Allowances"].max_row, NightAllowanceRequest.objects.count() + 1
        )

        exp_pdf = self.client.get(
            reverse("portal:admin_export_download", args=["night_allowance", "pdf"])
        )
        self.assertEqual(exp_pdf.status_code, 200)
        self.assertTrue(exp_pdf.content.startswith(b"%PDF-"))
