from datetime import timedelta
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from config.settings import build_database_config, resolve_secret_key
from portal.models import Attendance, Shift

User = get_user_model()


class ProductionReadinessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username="admin_prod", password="Password123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_prod", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")

    def tearDown(self):
        cache.clear()

    def test_resolve_secret_key_enforces_strong_key_in_production(self):
        # Dev mode allows fallback
        dev_key = resolve_secret_key({}, debug=True)
        self.assertTrue(dev_key)

        # Production mode rejects missing, short, or placeholder keys
        for bad_env in (
            {},
            {"DJANGO_SECRET_KEY": "short"},
            {"DJANGO_SECRET_KEY": "django-insecure-" + ("a" * 60)},
            {"DJANGO_SECRET_KEY": "replace-with-" + ("a" * 60)},
        ):
            with self.assertRaises(ImproperlyConfigured):
                resolve_secret_key(bad_env, debug=False)

        strong = "x" * 64
        self.assertEqual(resolve_secret_key({"DJANGO_SECRET_KEY": strong}, debug=False), strong)

    def test_build_database_config_supports_oracle_and_validates_credentials(self):
        base = Path("C:/portal")
        with self.assertRaises(ImproperlyConfigured):
            build_database_config({"DB_ENGINE": "oracle"}, base)

        cfg = build_database_config(
            {
                "DB_ENGINE": "oracle",
                "ORACLE_USER": "noc_app",
                "ORACLE_PASSWORD": "secret",
                "ORACLE_DSN": "mydb_high",
                "ORACLE_WALLET_LOCATION": "C:/wallet",
                "ORACLE_WALLET_PASSWORD": "wpass",
            },
            base,
        )
        self.assertEqual(cfg["ENGINE"], "django.db.backends.oracle")
        self.assertEqual(cfg["NAME"], "mydb_high")
        self.assertEqual(cfg["USER"], "noc_app")
        self.assertTrue(cfg["CONN_HEALTH_CHECKS"])
        self.assertEqual(cfg["OPTIONS"]["wallet_location"], "C:/wallet")

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_whitenoise_serves_static_files_and_branded_error_pages_when_debug_false(self):
        static_resp = self.client.get("/static/portal/css/login.css")
        self.assertEqual(static_resp.status_code, 200)

        not_found = self.client.get("/this-page-does-not-exist-xyz/")
        self.assertEqual(not_found.status_code, 404)
        self.assertContains(not_found, "Page Not Found", status_code=404)

        self.client.login(username="emp_prod", password="Password123!")
        forbidden = self.client.get(reverse("portal:admin_home"))
        self.assertEqual(forbidden.status_code, 403)
        self.assertContains(forbidden, "Access Denied", status_code=403)

    @override_settings(LOGIN_MAX_ATTEMPTS=3, LOGIN_LOCKOUT_SECONDS=300)
    def test_login_brute_force_rate_limiting(self):
        url = reverse("accounts:login")
        for _ in range(3):
            resp = self.client.post(url, {"username": "emp_prod", "password": "WrongPassword!"})
            self.assertEqual(resp.status_code, 200)

        # 4th attempt is throttled with HTTP 429
        blocked = self.client.post(url, {"username": "emp_prod", "password": "WrongPassword!"})
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "Too many failed sign-in attempts", status_code=429)

        # Clearing cache allows valid login and clears counter
        cache.clear()
        ok = self.client.post(url, {"username": "emp_prod", "password": "Password123!"})
        self.assertEqual(ok.status_code, 302)

    def test_exports_html_pagination_keeps_excel_download_complete(self):
        today = timezone.localdate()
        objs = [
            Attendance(
                employee=self.emp,
                att_date=today - timedelta(days=offset),
                shift=self.s1,
                in_time=self.s1.in_time,
                out_time=self.s1.out_time,
                status=Attendance.Status.PRESENT,
            )
            for offset in range(55)
        ]
        Attendance.objects.bulk_create(objs)

        self.client.login(username="admin_prod", password="Password123!")
        html_resp = self.client.get(reverse("portal:admin_exports"))
        self.assertEqual(html_resp.status_code, 200)
        self.assertEqual(html_resp.context["attendances"].count(), 55)
        self.assertEqual(len(html_resp.context["attendances_page"]), 50)
        self.assertContains(html_resp, "Page 1 of 2")

        # Excel export still includes all 55 rows (plus 1 header = 56)
        xlsx_resp = self.client.get(
            reverse("portal:admin_export_download", args=["attendance", "excel"])
        )
        self.assertEqual(xlsx_resp.status_code, 200)
        wb = load_workbook(BytesIO(xlsx_resp.content))
        self.assertEqual(wb["Attendance_Shift"].max_row, 56)
