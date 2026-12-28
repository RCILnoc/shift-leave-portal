from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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


class UXFriendlinessTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_ux",
            first_name="AdminLead",
            password="Password123!",
            role=User.Role.ADMIN,
        )
        self.emp = User.objects.create_user(
            username="emp_ux",
            first_name="Aarav",
            password="Password123!",
            role=User.Role.EMPLOYEE,
        )
        self.s3 = Shift.objects.get(shift_code="S3")
        self.today = timezone.localdate()
        self.hf = HolidayFile.objects.create(
            file_name="ux_cal.pdf", uploaded_by=self.admin, file_data=b"%PDF-1.4 cal"
        )
        Holiday.objects.create(
            holiday_date=self.today, holiday_name="UX Holiday", source_file=self.hf
        )
        Attendance.objects.create(employee=self.emp, att_date=self.today, shift=self.s3)
        LeaveRequest.objects.create(
            employee=self.emp,
            leave_type=LeaveRequest.LeaveType.CL,
            from_date=self.today + timedelta(days=2),
            to_date=self.today + timedelta(days=2),
        )

    def test_employee_guides_nav_badges_help_modal_and_interactive_hooks(self):
        self.client.login(username="emp_ux", password="Password123!")

        home = self.client.get(reverse("portal:employee_home"))
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "Welcome, Aarav!")
        self.assertContains(home, "How to Use This Portal")
        self.assertContains(home, 'id="help-modal-open"')
        self.assertContains(home, 'id="help-modal"')
        self.assertEqual(home.context["nav_eligible_cr_count"], 1)
        self.assertEqual(home.context["nav_eligible_night_count"], 1)

        att = self.client.get(reverse("portal:employee_attendance"))
        self.assertEqual(att.status_code, 200)
        self.assertContains(att, f'data-shift-id="{self.s3.pk}"')
        self.assertContains(att, "Tap Your Shift Card")

        lv = self.client.get(reverse("portal:employee_leave"))
        self.assertEqual(lv.status_code, 200)
        self.assertContains(lv, 'data-leave-day-calc="1"')
        self.assertContains(lv, 'id="leave-days-preview"')

        # Filtered empty state renders Clear Filters recovery button
        empty_lv = self.client.get(
            reverse("portal:employee_leave"), {"status": LeaveRequest.Status.REJECTED}
        )
        self.assertEqual(empty_lv.status_code, 200)
        self.assertContains(empty_lv, "Clear Filters")

    def test_admin_nav_badges_help_modal_and_confirm_prompts(self):
        CRRequest.objects.create(
            employee=self.emp,
            holiday_date=self.today,
            holiday_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        NightAllowanceRequest.objects.create(
            employee=self.emp,
            night_date=self.today,
            night_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        self.client.login(username="admin_ux", password="Password123!")

        home = self.client.get(reverse("portal:admin_home"))
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "Welcome, AdminLead!")
        self.assertContains(home, "Admin Quick Guide")
        self.assertContains(home, 'id="help-modal-open"')
        self.assertContains(home, 'id="confirm-modal"')
        self.assertEqual(home.context["nav_pending_cr"], 1)
        self.assertEqual(home.context["nav_pending_leaves"], 1)
        self.assertEqual(home.context["nav_pending_night_allowances"], 1)
        self.assertEqual(home.context["nav_total_pending"], 3)

        # Destructive actions carry data-confirm guard
        users_page = self.client.get(reverse("portal:admin_users_manage"))
        self.assertEqual(users_page.status_code, 200)
        self.assertContains(users_page, "data-confirm=")

        hol_page = self.client.get(reverse("portal:admin_holidays_manage"))
        self.assertEqual(hol_page.status_code, 200)
        self.assertContains(hol_page, "data-confirm=")
