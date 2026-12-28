from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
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
    NightAllowanceRequest,
    Shift,
)

User = get_user_model()


class DjangoAdminUITests(TestCase):
    def setUp(self):
        self.staff_admin = User.objects.create_superuser(
            username="super_admin",
            email="super@railtel.local",
            password="Password123!",
        )
        self.emp = User.objects.create_user(
            username="emp_adm_test",
            password="Password123!",
            role=User.Role.EMPLOYEE,
        )
        self.s3 = Shift.objects.get(shift_code="S3")
        self.today = timezone.localdate()
        self.hf = HolidayFile.objects.create(
            file_name="admin_cal_2026.pdf",
            uploaded_by=self.staff_admin,
            file_data=b"%PDF-1.4 cal",
        )
        Holiday.objects.create(
            holiday_date=self.today,
            holiday_name="Admin Test Holiday",
            source_file=self.hf,
        )
        Attendance.objects.create(employee=self.emp, att_date=self.today, shift=self.s3)
        self.cr = CRRequest.objects.create(
            employee=self.emp,
            holiday_date=self.today,
            holiday_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        self.leave = LeaveRequest.objects.create(
            employee=self.emp,
            leave_type=LeaveRequest.LeaveType.CL,
            from_date=self.today + timedelta(days=3),
            to_date=self.today + timedelta(days=3),
        )
        self.na = NightAllowanceRequest.objects.create(
            employee=self.emp,
            night_date=self.today,
            night_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )

    def test_django_admin_css_asset_discoverable(self):
        self.assertIsNotNone(finders.find("portal/css/django_admin.css"))

    def test_django_admin_login_page_is_modernized(self):
        resp = self.client.get(reverse("admin:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "MPLS NOC AMS")
        self.assertContains(resp, "Django System Administration Sign In")
        self.assertContains(resp, "railtel-logo.png")
        self.assertContains(resp, "django_admin.css")
        self.assertContains(resp, "Back to Main Portal Login")

    def test_non_staff_employee_cannot_access_django_admin(self):
        self.client.login(username="emp_adm_test", password="Password123!")
        resp = self.client.get(reverse("admin:index"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/django-admin/login/", resp["Location"])

    def test_staff_admin_dashboard_changelists_and_change_forms(self):
        self.client.login(username="super_admin", password="Password123!")

        idx = self.client.get(reverse("admin:index"))
        self.assertEqual(idx.status_code, 200)
        self.assertContains(idx, "MPLS NOC AMS")
        self.assertContains(idx, "System Control Center")
        self.assertContains(idx, "Portal Console")
        self.assertContains(idx, "django_admin.css")
        self.assertContains(idx, "railtel-logo.png")
        self.assertContains(idx, "Pending Night Allowances")
        self.assertContains(idx, "Active Employees")

        changelist_names = (
            "admin:accounts_user_changelist",
            "admin:portal_shift_changelist",
            "admin:portal_holidayfile_changelist",
            "admin:portal_holiday_changelist",
            "admin:portal_attendance_changelist",
            "admin:portal_crrequest_changelist",
            "admin:portal_crredemption_changelist",
            "admin:portal_leaverequest_changelist",
            "admin:portal_nightallowancerequest_changelist",
        )
        for name in changelist_names:
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f"Failed changelist: {name}")
            self.assertContains(resp, "django_admin.css")

        # Badge HTML rendered in key changelists
        na_list = self.client.get(reverse("admin:portal_nightallowancerequest_changelist"))
        self.assertContains(na_list, "adm-badge-night")
        self.assertContains(na_list, "adm-badge-pending")

        user_list = self.client.get(reverse("admin:accounts_user_changelist"))
        self.assertContains(user_list, "adm-badge-admin")
        self.assertContains(user_list, "adm-badge-employee")

        # Change forms load cleanly
        self.assertEqual(
            self.client.get(reverse("admin:accounts_user_change", args=[self.emp.pk])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                reverse("admin:portal_nightallowancerequest_change", args=[self.na.pk])
            ).status_code,
            200,
        )

    def test_bulk_admin_actions_execute_transactional_decisions(self):
        self.client.login(username="super_admin", password="Password123!")

        # Approve Night Allowance via Django Admin bulk action
        na_url = reverse("admin:portal_nightallowancerequest_changelist")
        resp_na = self.client.post(
            na_url,
            {
                "action": "approve_selected_night_allowances",
                "_selected_action": [str(self.na.pk)],
            },
        )
        self.assertRedirects(resp_na, na_url)
        self.na.refresh_from_db()
        self.assertEqual(self.na.status, NightAllowanceRequest.Status.APPROVED)
        self.assertIsNotNone(self.na.decided_at)

        # Approve CR via Django Admin bulk action
        cr_url = reverse("admin:portal_crrequest_changelist")
        resp_cr = self.client.post(
            cr_url,
            {
                "action": "approve_selected_crs",
                "_selected_action": [str(self.cr.pk)],
            },
        )
        self.assertRedirects(resp_cr, cr_url)
        self.cr.refresh_from_db()
        self.assertEqual(self.cr.status, CRRequest.Status.CREDITED)
        self.assertEqual(self.cr.credited_month, self.today.strftime("%Y-%m"))

        # Approve Leave via Django Admin bulk action
        lv_url = reverse("admin:portal_leaverequest_changelist")
        resp_lv = self.client.post(
            lv_url,
            {
                "action": "approve_selected_leaves",
                "_selected_action": [str(self.leave.pk)],
            },
        )
        self.assertRedirects(resp_lv, lv_url)
        self.leave.refresh_from_db()
        self.assertEqual(self.leave.status, LeaveRequest.Status.APPROVED)
        self.assertIsNotNone(self.leave.decided_at)

    def test_django_admin_attendance_allows_any_date_and_auto_fills_shift_times(self):
        self.client.login(username="super_admin", password="Password123!")
        s1 = Shift.objects.get(shift_code="S1")
        add_url = reverse("admin:portal_attendance_add")

        # Add form does not require or render editable in_time / out_time inputs
        get_resp = self.client.get(add_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertNotContains(get_resp, 'name="in_time"')
        self.assertNotContains(get_resp, 'name="out_time"')

        # Admin can mark Present 30 days back without specifying in_time/out_time
        past_date = self.today - timedelta(days=30)
        resp_past = self.client.post(
            add_url,
            {
                "employee": self.emp.pk,
                "att_date": past_date.isoformat(),
                "shift": self.s3.pk,
            },
        )
        self.assertEqual(resp_past.status_code, 302)
        att_past = Attendance.objects.get(employee=self.emp, att_date=past_date)
        self.assertEqual(att_past.status, Attendance.Status.PRESENT)
        self.assertEqual(att_past.in_time, time(22, 0))
        self.assertEqual(att_past.out_time, time(6, 0))

        # Admin can also mark Present for a future date (10 days ahead)
        future_date = self.today + timedelta(days=10)
        resp_future = self.client.post(
            add_url,
            {
                "employee": self.emp.pk,
                "att_date": future_date.isoformat(),
                "shift": s1.pk,
            },
        )
        self.assertEqual(resp_future.status_code, 302)
        att_future = Attendance.objects.get(employee=self.emp, att_date=future_date)
        self.assertEqual(att_future.in_time, time(6, 0))
        self.assertEqual(att_future.out_time, time(14, 0))

        # Duplicate (employee, att_date) is still rejected cleanly
        resp_dup = self.client.post(
            add_url,
            {
                "employee": self.emp.pk,
                "att_date": past_date.isoformat(),
                "shift": s1.pk,
            },
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(
            Attendance.objects.filter(employee=self.emp, att_date=past_date).count(), 1
        )

        # Changing shift on an existing Attendance auto-updates in_time/out_time
        change_url = reverse("admin:portal_attendance_change", args=[att_future.pk])
        resp_chg = self.client.post(
            change_url,
            {
                "employee": self.emp.pk,
                "att_date": future_date.isoformat(),
                "shift": self.s3.pk,
            },
        )
        self.assertEqual(resp_chg.status_code, 302)
        att_future.refresh_from_db()
        self.assertEqual(att_future.in_time, time(22, 0))
        self.assertEqual(att_future.out_time, time(6, 0))
