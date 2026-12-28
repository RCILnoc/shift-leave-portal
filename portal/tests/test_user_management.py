from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AdminUserManagementTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_um", password="StrongPassword123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_um",
            password="StrongPassword123!",
            role=User.Role.EMPLOYEE,
            first_name="Amit",
            last_name="Verma",
            email="amit@railtel.in",
        )

    def test_rbac_on_user_management_endpoints(self):
        get_urls = [
            reverse("portal:admin_users_manage"),
            reverse("portal:admin_user_edit", args=[self.emp.pk]),
            reverse("portal:admin_user_password", args=[self.emp.pk]),
        ]
        toggle_url = reverse("portal:admin_user_toggle_active", args=[self.emp.pk])

        # Anonymous redirects to login
        for url in get_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp["Location"])

        # Employee blocked (403)
        self.client.login(username="emp_um", password="StrongPassword123!")
        for url in get_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(toggle_url).status_code, 403)

        # Admin allowed (200)
        self.client.login(username="admin_um", password="StrongPassword123!")
        for url in get_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "railtel-logo.png")

    def test_admin_creates_employee_and_admin_users_with_hashed_passwords(self):
        self.client.login(username="admin_um", password="StrongPassword123!")
        url = reverse("portal:admin_users_manage")

        # Valid employee creation
        resp = self.client.post(
            url,
            {
                "username": "priya.nair",
                "role": User.Role.EMPLOYEE,
                "first_name": "Priya",
                "last_name": "Nair",
                "email": "priya@railtel.in",
                "password1": "SecurePass#2026",
                "password2": "SecurePass#2026",
            },
        )
        self.assertRedirects(resp, url)
        created = User.objects.get(username="priya.nair")
        self.assertEqual(created.role, User.Role.EMPLOYEE)
        self.assertTrue(created.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(created.check_password("SecurePass#2026"))

        # Duplicate username rejected
        dup_resp = self.client.post(
            url,
            {
                "username": "priya.nair",
                "role": User.Role.EMPLOYEE,
                "password1": "SecurePass#2026",
                "password2": "SecurePass#2026",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertTrue(dup_resp.context["form"].errors)

        # Mismatched passwords rejected
        mismatch_resp = self.client.post(
            url,
            {
                "username": "new_emp",
                "role": User.Role.EMPLOYEE,
                "password1": "SecurePass#2026",
                "password2": "DifferentPass#2026",
            },
        )
        self.assertEqual(mismatch_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="new_emp").exists())

    def test_admin_edit_and_self_lockout_protection(self):
        self.client.login(username="admin_um", password="StrongPassword123!")

        # Edit employee -> promote to ADMIN and update name
        edit_emp_url = reverse("portal:admin_user_edit", args=[self.emp.pk])
        resp = self.client.post(
            edit_emp_url,
            {
                "first_name": "Amit K.",
                "last_name": "Verma",
                "email": "amit.k@railtel.in",
                "role": User.Role.ADMIN,
                "is_active": "on",
            },
        )
        self.assertRedirects(resp, reverse("portal:admin_users_manage"))
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.first_name, "Amit K.")
        self.assertEqual(self.emp.role, User.Role.ADMIN)

        # Self-demotion & self-deactivation blocked
        edit_self_url = reverse("portal:admin_user_edit", args=[self.admin.pk])
        self_resp = self.client.post(
            edit_self_url,
            {
                "first_name": "",
                "last_name": "",
                "email": "",
                "role": User.Role.EMPLOYEE,
            },
        )
        self.assertEqual(self_resp.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.ADMIN)
        self.assertTrue(self.admin.is_active)

    def test_toggle_active_and_password_reset(self):
        self.client.login(username="admin_um", password="StrongPassword123!")

        # Toggle self blocked
        self.client.post(reverse("portal:admin_user_toggle_active", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

        # Deactivate employee -> blocks login; reactivate -> allows login
        toggle_emp = reverse("portal:admin_user_toggle_active", args=[self.emp.pk])
        self.client.post(toggle_emp)
        self.emp.refresh_from_db()
        self.assertFalse(self.emp.is_active)
        self.assertFalse(self.client.login(username="emp_um", password="StrongPassword123!"))

        self.client.login(username="admin_um", password="StrongPassword123!")
        self.client.post(toggle_emp)
        self.emp.refresh_from_db()
        self.assertTrue(self.emp.is_active)

        # Reset password
        pw_url = reverse("portal:admin_user_password", args=[self.emp.pk])
        pw_resp = self.client.post(
            pw_url,
            {
                "new_password1": "BrandNewPass#99",
                "new_password2": "BrandNewPass#99",
            },
        )
        self.assertRedirects(pw_resp, reverse("portal:admin_users_manage"))
        self.emp.refresh_from_db()
        self.assertFalse(self.emp.check_password("StrongPassword123!"))
        self.assertTrue(self.emp.check_password("BrandNewPass#99"))
