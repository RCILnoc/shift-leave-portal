from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from portal.models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    Shift,
)
from portal.services import decide_cr_request

User = get_user_model()


class EmployeeWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_e", password="Password123!", role=User.Role.ADMIN
        )
        self.emp1 = User.objects.create_user(
            username="emp1", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.emp2 = User.objects.create_user(
            username="emp2", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s2 = Shift.objects.get(shift_code="S2")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.hf = HolidayFile.objects.create(
            file_name="company_2026.pdf",
            uploaded_by=self.admin,
            file_data=b"%PDF-1.4 holiday list",
        )
        self.client.login(username="emp1", password="Password123!")

    def test_attendance_displays_shifts_and_validates_payload(self):
        today = timezone.localdate()
        url = reverse("portal:employee_attendance")

        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "S1")
        self.assertContains(resp, "06:00")
        self.assertContains(resp, "S3")
        self.assertContains(resp, "22:00")

        # Mark today with forged in_time/out_time -> server ignores forged times and copies from Shift
        post_resp = self.client.post(
            url,
            {
                "att_date": today.isoformat(),
                "shift": self.s3.pk,
                "in_time": "00:00",
                "out_time": "23:59",
            },
        )
        self.assertRedirects(post_resp, url)
        att = Attendance.objects.get(employee=self.emp1, att_date=today)
        self.assertEqual(att.in_time, time(22, 0))
        self.assertEqual(att.out_time, time(6, 0))
        self.assertEqual(att.status, Attendance.Status.PRESENT)

        # Mark 4 days back succeeds
        four_back = today - timedelta(days=4)
        post_4 = self.client.post(url, {"att_date": four_back.isoformat(), "shift": self.s1.pk})
        self.assertRedirects(post_4, url)
        self.assertTrue(Attendance.objects.filter(employee=self.emp1, att_date=four_back).exists())

        # Duplicate date rejected
        dup_resp = self.client.post(url, {"att_date": today.isoformat(), "shift": self.s2.pk})
        self.assertEqual(dup_resp.status_code, 200)
        self.assertEqual(Attendance.objects.filter(employee=self.emp1, att_date=today).count(), 1)

        # Future date rejected
        future_resp = self.client.post(
            url, {"att_date": (today + timedelta(days=1)).isoformat(), "shift": self.s1.pk}
        )
        self.assertEqual(future_resp.status_code, 200)
        self.assertFalse(
            Attendance.objects.filter(employee=self.emp1, att_date=today + timedelta(days=1)).exists()
        )

        # 5 days back rejected
        old_resp = self.client.post(
            url, {"att_date": (today - timedelta(days=5)).isoformat(), "shift": self.s1.pk}
        )
        self.assertEqual(old_resp.status_code, 200)
        self.assertFalse(
            Attendance.objects.filter(employee=self.emp1, att_date=today - timedelta(days=5)).exists()
        )

    def test_holiday_attendance_enables_cr_application_and_blocks_tampering(self):
        today = timezone.localdate()
        Holiday.objects.create(
            holiday_date=today, holiday_name="Company Holiday", source_file=self.hf
        )
        Attendance.objects.create(employee=self.emp1, att_date=today, shift=self.s2)

        # Attendance page shows eligibility
        att_resp = self.client.get(reverse("portal:employee_attendance"))
        self.assertContains(att_resp, "Eligible for CR")

        cr_url = reverse("portal:employee_cr")
        # Mismatched holiday_month rejected
        bad_month = self.client.post(
            cr_url,
            {
                "holiday_date": today.isoformat(),
                "holiday_month": "1999-01",
                "shift": self.s2.pk,
            },
        )
        self.assertEqual(bad_month.status_code, 200)
        self.assertEqual(CRRequest.objects.count(), 0)

        # Valid CR application succeeds
        ok_resp = self.client.post(
            cr_url,
            {
                "holiday_date": today.isoformat(),
                "holiday_month": today.strftime("%Y-%m"),
                "shift": self.s2.pk,
            },
        )
        self.assertRedirects(ok_resp, cr_url)
        cr = CRRequest.objects.get(employee=self.emp1, holiday_date=today)
        self.assertEqual(cr.status, CRRequest.Status.PENDING)
        self.assertEqual(cr.holiday_month, today.strftime("%Y-%m"))

        # Second CR application for same holiday rejected
        dup_cr = self.client.post(
            cr_url,
            {
                "holiday_date": today.isoformat(),
                "holiday_month": today.strftime("%Y-%m"),
                "shift": self.s2.pk,
            },
        )
        self.assertEqual(dup_cr.status_code, 200)
        self.assertEqual(CRRequest.objects.filter(employee=self.emp1, holiday_date=today).count(), 1)

    def test_cr_redemption_and_cross_employee_isolation(self):
        hol_date = timezone.localdate() - timedelta(days=1)
        Holiday.objects.create(holiday_date=hol_date, holiday_name="Festival", source_file=self.hf)
        Attendance.objects.create(employee=self.emp1, att_date=hol_date, shift=self.s1)
        Attendance.objects.create(employee=self.emp2, att_date=hol_date, shift=self.s1)

        cr1 = CRRequest.objects.create(
            employee=self.emp1,
            holiday_date=hol_date,
            holiday_month=hol_date.strftime("%Y-%m"),
            shift=self.s1,
        )
        cr2 = CRRequest.objects.create(
            employee=self.emp2,
            holiday_date=hol_date,
            holiday_month=hol_date.strftime("%Y-%m"),
            shift=self.s1,
        )
        decide_cr_request(cr1.pk, "approve")
        decide_cr_request(cr2.pk, "approve")

        redeem_url = reverse("portal:employee_cr_redeem")
        target_day = hol_date + timedelta(days=7)

        # Cannot redeem another employee's CR
        other_resp = self.client.post(
            redeem_url,
            {
                "cr_request": cr2.pk,
                "from_date": target_day.isoformat(),
                "to_date": target_day.isoformat(),
            },
        )
        self.assertEqual(other_resp.status_code, 200)
        self.assertEqual(CRRedemption.objects.count(), 0)

        # Multi-day redemption rejected
        multi_resp = self.client.post(
            redeem_url,
            {
                "cr_request": cr1.pk,
                "from_date": target_day.isoformat(),
                "to_date": (target_day + timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(multi_resp.status_code, 200)
        self.assertEqual(CRRedemption.objects.count(), 0)

        # Valid 1-day redemption succeeds
        ok_resp = self.client.post(
            redeem_url,
            {
                "cr_request": cr1.pk,
                "from_date": target_day.isoformat(),
                "to_date": target_day.isoformat(),
            },
        )
        self.assertRedirects(ok_resp, redeem_url)
        red = CRRedemption.objects.get(employee=self.emp1, cr_request=cr1)
        self.assertEqual(red.redeem_month, hol_date.strftime("%Y-%m"))
        self.assertEqual(red.status, CRRedemption.Status.PENDING)

        # Duplicate redemption for same CR rejected
        dup_red = self.client.post(
            redeem_url,
            {
                "cr_request": cr1.pk,
                "from_date": (target_day + timedelta(days=2)).isoformat(),
                "to_date": (target_day + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(dup_red.status_code, 200)
        self.assertEqual(CRRedemption.objects.filter(cr_request=cr1).count(), 1)

    def test_leave_workflow_and_attendance_never_blocked_by_leave(self):
        today = timezone.localdate()
        leave_url = reverse("portal:employee_leave")

        # 1-day CL on today
        resp1 = self.client.post(
            leave_url,
            {
                "leave_type": LeaveRequest.LeaveType.CL,
                "from_date": today.isoformat(),
                "to_date": today.isoformat(),
            },
        )
        self.assertRedirects(resp1, leave_url)
        leave = LeaveRequest.objects.get(employee=self.emp1)
        self.assertEqual(leave.total_days, 1)
        self.assertEqual(leave.status, LeaveRequest.Status.PENDING)

        # Overlapping leave rejected
        overlap_resp = self.client.post(
            leave_url,
            {
                "leave_type": LeaveRequest.LeaveType.PAID_LEAVE,
                "from_date": today.isoformat(),
                "to_date": (today + timedelta(days=2)).isoformat(),
            },
        )
        self.assertEqual(overlap_resp.status_code, 200)
        self.assertEqual(LeaveRequest.objects.filter(employee=self.emp1).count(), 1)

        # Multi-day Paid Leave on non-overlapping dates succeeds
        resp2 = self.client.post(
            leave_url,
            {
                "leave_type": LeaveRequest.LeaveType.PAID_LEAVE,
                "from_date": (today + timedelta(days=5)).isoformat(),
                "to_date": (today + timedelta(days=7)).isoformat(),
            },
        )
        self.assertRedirects(resp2, leave_url)
        self.assertEqual(LeaveRequest.objects.filter(employee=self.emp1).count(), 2)

        # Optional Attendance on today is NEVER blocked by pending/approved leave
        leave.status = LeaveRequest.Status.APPROVED
        leave.save(update_fields=["status"])
        att_resp = self.client.post(
            reverse("portal:employee_attendance"),
            {"att_date": today.isoformat(), "shift": self.s1.pk},
        )
        self.assertRedirects(att_resp, reverse("portal:employee_attendance"))
        self.assertTrue(Attendance.objects.filter(employee=self.emp1, att_date=today).exists())
