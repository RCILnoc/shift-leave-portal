from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class UIAndBrandingTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_ui", password="Password123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_ui", password="Password123!", role=User.Role.EMPLOYEE
        )

    def test_static_assets_discoverable(self):
        for asset in (
            "portal/css/login.css",
            "portal/css/app.css",
            "portal/js/login.js",
            "portal/js/app.js",
            "portal/js/calendar.js",
            "portal/img/railtel-logo.png",
            "portal/img/login-network-bg.jpg",
        ):
            self.assertIsNotNone(finders.find(asset), f"Missing static asset: {asset}")

    def test_login_page_branding_static_backdrop_and_controls(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "MPLS NOC AMS")
        self.assertContains(resp, "Attendance &amp; Shift Portal")
        self.assertContains(resp, "Sign In to System")
        self.assertContains(resp, "railtel-logo.png")
        self.assertContains(resp, "NOC LIVE")
        self.assertContains(resp, "network-backdrop")
        self.assertNotContains(resp, 'id="network-anim"')
        self.assertContains(resp, "login.js")
        self.assertContains(resp, 'id="toggle-password"')
        self.assertContains(
            resp, "User accounts are provisioned exclusively by System Administrators."
        )

    def test_authenticated_admin_and_employee_shells_render_branded_ui(self):
        self.client.login(username="admin_ui", password="Password123!")
        for name in (
            "portal:admin_home",
            "portal:admin_cr_manage",
            "portal:admin_cr_redemption_manage",
            "portal:admin_leave_manage",
            "portal:admin_night_allowance_manage",
            "portal:admin_holidays_manage",
            "portal:admin_exports",
            "portal:calendar_view",
            "portal:holidays_list",
        ):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "IPMPL NOC AMS")
            self.assertContains(resp, "Admin Console")
            self.assertContains(resp, "railtel-logo.png")

        self.client.login(username="emp_ui", password="Password123!")
        for name in (
            "portal:employee_home",
            "portal:employee_attendance",
            "portal:employee_night_allowance",
            "portal:employee_cr",
            "portal:employee_cr_redeem",
            "portal:employee_leave",
            "portal:calendar_view",
            "portal:holidays_list",
        ):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "IPMPL NOC AMS")
            self.assertContains(resp, "Employee Portal")
            self.assertContains(resp, "railtel-logo.png")
