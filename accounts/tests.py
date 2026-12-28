from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountsAuthTests(TestCase):
    def test_create_user_defaults_to_employee_and_hashes_password(self):
        user = User.objects.create_user(username="emp1", password="StrongPassword123!")
        self.assertEqual(user.role, User.Role.EMPLOYEE)
        self.assertTrue(user.is_employee_role)
        self.assertFalse(user.is_admin_role)
        self.assertNotEqual(user.password, "StrongPassword123!")
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password("StrongPassword123!"))

    def test_create_superuser_defaults_to_admin(self):
        admin_user = User.objects.create_superuser(
            username="admin1",
            email="admin@example.com",
            password="StrongPassword123!",
        )
        self.assertEqual(admin_user.role, User.Role.ADMIN)
        self.assertTrue(admin_user.is_admin_role)
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)

    def test_login_redirects_admin_to_admin_portal(self):
        User.objects.create_user(
            username="admin_login",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "admin_login", "password": "StrongPassword123!"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], reverse("portal:admin_home"))

    def test_login_redirects_employee_to_employee_portal(self):
        User.objects.create_user(
            username="emp_login",
            password="StrongPassword123!",
            role=User.Role.EMPLOYEE,
        )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "emp_login", "password": "StrongPassword123!"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], reverse("portal:employee_home"))

    def test_logout_requires_post_and_logs_out_user(self):
        User.objects.create_user(
            username="emp_logout",
            password="StrongPassword123!",
            role=User.Role.EMPLOYEE,
        )
        self.client.login(username="emp_logout", password="StrongPassword123!")

        get_resp = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_resp.status_code, 405)

        post_resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_resp, reverse("accounts:login"))
        home_resp = self.client.get(reverse("accounts:home"))
        self.assertRedirects(home_resp, reverse("accounts:login"))
