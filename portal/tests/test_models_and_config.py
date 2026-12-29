from datetime import date, time, timedelta
from pathlib import Path
import sqlite3
import tempfile

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.test import RequestFactory, TestCase
from django.utils import timezone

from config.settings import build_database_config
from portal.admin import HolidayFileAdmin
from portal.apps import _enable_sqlite_pragmas
from portal.models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    HolidayFile,
    LeaveRequest,
    Shift,
)
from portal.services import decide_cr_request, sanitize_download_filename

User = get_user_model()


class DatabaseConfigTests(TestCase):
    def test_build_database_config_default_sqlite_path(self):
        base = Path("C:/portal")
        cfg = build_database_config({}, base)
        self.assertEqual(cfg["ENGINE"], "django.db.backends.sqlite3")
        self.assertEqual(cfg["NAME"], base / "db.sqlite3")
        self.assertEqual(cfg["OPTIONS"], {"timeout": 20})

    def test_build_database_config_custom_sqlite_path(self):
        base = Path("C:/portal")
        cfg = build_database_config({"SQLITE_DB_PATH": "D:/data/company_portal.sqlite3"}, base)
        self.assertEqual(cfg["ENGINE"], "django.db.backends.sqlite3")
        self.assertEqual(cfg["NAME"], Path("D:/data/company_portal.sqlite3"))
        self.assertEqual(cfg["OPTIONS"], {"timeout": 20})

    def test_sqlite_pragmas_enabled_on_file_db(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "test_wal.sqlite3"
            conn = sqlite3.connect(db_file)
            try:
                class DummyCursor:
                    def __init__(self, inner):
                        self._inner = inner

                    def __enter__(self):
                        return self._inner

                    def __exit__(self, exc_type, exc, tb):
                        self._inner.close()

                class DummyConnection:
                    vendor = "sqlite"
                    settings_dict = {"NAME": db_file}

                    def cursor(self):
                        return DummyCursor(conn.cursor())

                _enable_sqlite_pragmas(None, DummyConnection())
                cur = conn.cursor()
                try:
                    cur.execute("PRAGMA journal_mode;")
                    journal_mode = cur.fetchone()[0]
                    cur.execute("PRAGMA foreign_keys;")
                    foreign_keys = cur.fetchone()[0]
                finally:
                    cur.close()
                self.assertEqual(str(journal_mode).lower(), "wal")
                self.assertEqual(foreign_keys, 1)
            finally:
                conn.close()

    def test_holiday_file_admin_disallows_empty_blob_add(self):
        superuser = User.objects.create_superuser(
            username="super_admin_test",
            email="super@example.com",
            password="Password123!",
        )
        req = RequestFactory().get("/django-admin/portal/holidayfile/add/")
        req.user = superuser
        model_admin = HolidayFileAdmin(HolidayFile, admin.site)
        self.assertFalse(model_admin.has_add_permission(req))


class SeededShiftsAndModelConstraintTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_m", password="Password123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_m", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.hf = HolidayFile.objects.create(
            file_name="2026_holidays.pdf",
            uploaded_by=self.admin,
            file_data=b"%PDF-1.4 sample",
        )

    def test_four_predefined_shifts_seeded_by_migration(self):
        shifts = list(
            Shift.objects.order_by("shift_code").values_list(
                "shift_code", "shift_name", "in_time", "out_time"
            )
        )
        self.assertEqual(
            shifts,
            [
                ("S1", "Morning", time(6, 0), time(14, 0)),
                ("S2", "Day", time(14, 0), time(22, 0)),
                ("S3", "Night", time(22, 0), time(6, 0)),
                ("S4", "General", time(9, 0), time(17, 0)),
            ],
        )

    def test_attendance_5_day_window_unique_and_auto_times(self):
        today = timezone.localdate()

        # Today and 4 days back are valid
        att_today = Attendance(employee=self.emp, att_date=today, shift=self.s3)
        att_today.full_clean()
        att_today.save()
        self.assertEqual(att_today.in_time, time(22, 0))
        self.assertEqual(att_today.out_time, time(6, 0))
        self.assertEqual(att_today.status, Attendance.Status.PRESENT)

        att_4_back = Attendance(
            employee=self.emp, att_date=today - timedelta(days=4), shift=self.s1
        )
        att_4_back.full_clean()
        att_4_back.save()

        # Future date blocked
        with self.assertRaises(ValidationError):
            Attendance(
                employee=self.emp, att_date=today + timedelta(days=1), shift=self.s1
            ).full_clean()

        # 5 days back blocked
        with self.assertRaises(ValidationError):
            Attendance(
                employee=self.emp, att_date=today - timedelta(days=5), shift=self.s1
            ).full_clean()

        # Duplicate date blocked by DB unique constraint
        with self.assertRaises(IntegrityError):
            Attendance.objects.create(
                employee=self.emp,
                att_date=today,
                shift=self.s1,
                in_time=self.s1.in_time,
                out_time=self.s1.out_time,
            )

    def test_cr_request_eligibility_and_uniqueness(self):
        today = timezone.localdate()
        Holiday.objects.create(
            holiday_date=today, holiday_name="Test Holiday", source_file=self.hf
        )

        # Without attendance -> rejected
        with self.assertRaises(ValidationError):
            CRRequest(
                employee=self.emp,
                holiday_date=today,
                holiday_month=today.strftime("%Y-%m"),
                shift=self.s1,
            ).full_clean()

        Attendance.objects.create(employee=self.emp, att_date=today, shift=self.s1)

        # Valid CR request
        cr = CRRequest(employee=self.emp, holiday_date=today, shift=self.s1)
        cr.full_clean()
        cr.save()
        self.assertEqual(cr.holiday_month, today.strftime("%Y-%m"))

        # Duplicate CR for same holiday date -> IntegrityError
        with self.assertRaises(IntegrityError):
            CRRequest.objects.create(
                employee=self.emp,
                holiday_date=today,
                holiday_month=today.strftime("%Y-%m"),
                shift=self.s1,
            )

    def test_cr_redemption_rules_and_leave_overlaps(self):
        hol_date = timezone.localdate() - timedelta(days=2)
        Holiday.objects.create(
            holiday_date=hol_date, holiday_name="Holiday 1", source_file=self.hf
        )
        Attendance.objects.create(employee=self.emp, att_date=hol_date, shift=self.s1)
        cr = CRRequest.objects.create(
            employee=self.emp,
            holiday_date=hol_date,
            holiday_month=hol_date.strftime("%Y-%m"),
            shift=self.s1,
        )
        cr = decide_cr_request(cr.pk, "approve", "Credited")

        # Multi-day redemption blocked
        with self.assertRaises(ValidationError):
            CRRedemption(
                employee=self.emp,
                cr_request=cr,
                from_date=hol_date + timedelta(days=5),
                to_date=hol_date + timedelta(days=6),
            ).full_clean()

        # On or before holiday_date blocked
        with self.assertRaises(ValidationError):
            CRRedemption(
                employee=self.emp,
                cr_request=cr,
                from_date=hol_date,
                to_date=hol_date,
            ).full_clean()

        # Valid 1-day redemption
        redeem_day = hol_date + timedelta(days=5)
        redemption = CRRedemption(
            employee=self.emp,
            cr_request=cr,
            from_date=redeem_day,
            to_date=redeem_day,
        )
        redemption.full_clean()
        redemption.save()
        self.assertEqual(redemption.redeem_month, cr.credited_month)

        # Overlapping leave request blocked
        with self.assertRaises(ValidationError):
            LeaveRequest(
                employee=self.emp,
                leave_type=LeaveRequest.LeaveType.CL,
                from_date=redeem_day - timedelta(days=1),
                to_date=redeem_day + timedelta(days=1),
            ).full_clean()

    def test_leave_request_bounds_and_holiday_overlap_allowed(self):
        past_day = date(2026, 1, 10)
        Holiday.objects.create(
            holiday_date=past_day, holiday_name="Past Holiday", source_file=self.hf
        )

        # Past leave & spanning holiday allowed
        leave = LeaveRequest(
            employee=self.emp,
            leave_type=LeaveRequest.LeaveType.MEDICAL_LEAVE,
            from_date=past_day - timedelta(days=1),
            to_date=past_day + timedelta(days=1),
        )
        leave.full_clean()
        leave.save()
        self.assertEqual(leave.total_days, 3)

        # to_date < from_date rejected
        with self.assertRaises(ValidationError):
            LeaveRequest(
                employee=self.emp,
                leave_type=LeaveRequest.LeaveType.CL,
                from_date=date(2026, 5, 10),
                to_date=date(2026, 5, 9),
            ).full_clean()

    def test_deleting_user_with_history_raises_protected_error(self):
        today = timezone.localdate()
        Attendance.objects.create(employee=self.emp, att_date=today, shift=self.s1)
        with self.assertRaises(ProtectedError):
            self.emp.delete()

    def test_sanitize_download_filename(self):
        self.assertEqual(
            sanitize_download_filename("../../evil\r\nheader.pdf"),
            "evil__header.pdf",
        )
        self.assertEqual(sanitize_download_filename("   "), "holiday_calendar.pdf")
        self.assertEqual(sanitize_download_filename("calendar_2026"), "calendar_2026.pdf")
