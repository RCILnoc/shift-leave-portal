from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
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


class AdminWorkflowAndRBACTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_a", password="Password123!", role=User.Role.ADMIN
        )
        self.emp = User.objects.create_user(
            username="emp_a", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")

    def test_rbac_strict_isolation_and_shared_holidays(self):
        admin_urls = [
            reverse("portal:admin_home"),
            reverse("portal:admin_cr_manage"),
            reverse("portal:admin_cr_redemption_manage"),
            reverse("portal:admin_leave_manage"),
            reverse("portal:admin_night_allowance_manage"),
            reverse("portal:admin_holidays_manage"),
        ]
        employee_urls = [
            reverse("portal:employee_home"),
            reverse("portal:employee_attendance"),
            reverse("portal:employee_night_allowance"),
            reverse("portal:employee_cr"),
            reverse("portal:employee_cr_redeem"),
            reverse("portal:employee_leave"),
        ]
        shared_urls = [
            reverse("portal:holidays_list"),
            reverse("portal:calendar_view"),
            f"{reverse('portal:calendar_day_details')}?date={timezone.localdate().isoformat()}",
        ]

        # Anonymous redirects to login
        for url in admin_urls + employee_urls + shared_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp["Location"])

        # Employee blocked from Admin pages (403), allowed Employee & Shared
        self.client.login(username="emp_a", password="Password123!")
        for url in admin_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        for url in employee_urls + shared_urls:
            self.assertEqual(self.client.get(url).status_code, 200)

        # Admin blocked from Employee pages (403), allowed Admin & Shared
        self.client.login(username="admin_a", password="Password123!")
        for url in employee_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        for url in admin_urls + shared_urls:
            self.assertEqual(self.client.get(url).status_code, 200)

    @override_settings(MAX_HOLIDAY_PDF_MB=1)
    def test_holiday_pdf_upload_validation_download_and_delete_protection(self):
        self.client.login(username="admin_a", password="Password123!")
        url = reverse("portal:admin_holidays_manage")

        # Spoofed PDF (wrong magic bytes) rejected
        bad_pdf = SimpleUploadedFile("fake.pdf", b"NOT A PDF", content_type="application/pdf")
        resp_bad = self.client.post(url, {"form_type": "upload_pdf", "pdf_file": bad_pdf})
        self.assertEqual(resp_bad.status_code, 200)
        self.assertEqual(HolidayFile.objects.count(), 0)

        # Oversized PDF rejected (> 1 MB)
        big_pdf = SimpleUploadedFile(
            "huge.pdf", b"%PDF-" + (b"0" * (1024 * 1024 + 10)), content_type="application/pdf"
        )
        resp_big = self.client.post(url, {"form_type": "upload_pdf", "pdf_file": big_pdf})
        self.assertEqual(resp_big.status_code, 200)
        self.assertEqual(HolidayFile.objects.count(), 0)

        # Valid PDF uploaded and stored in Oracle BLOB field
        good_pdf = SimpleUploadedFile(
            "holidays_2026.pdf",
            b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n",
            content_type="application/pdf",
        )
        resp_ok = self.client.post(url, {"form_type": "upload_pdf", "pdf_file": good_pdf})
        self.assertRedirects(resp_ok, url)
        hf = HolidayFile.objects.get()
        self.assertEqual(bytes(hf.file_data), b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n")

        # Employee can download the PDF with safe Content-Disposition
        self.client.login(username="emp_a", password="Password123!")
        dl_resp = self.client.get(reverse("portal:holiday_file_download", args=[hf.pk]))
        self.assertEqual(dl_resp.status_code, 200)
        self.assertEqual(dl_resp["Content-Type"], "application/pdf")
        self.assertIn('filename="holidays_2026.pdf"', dl_resp["Content-Disposition"])
        self.assertEqual(dl_resp.content, b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n")

        # Admin adds two holidays
        self.client.login(username="admin_a", password="Password123!")
        hol_unused = timezone.localdate()
        hol_used = timezone.localdate() - timedelta(days=1)

        self.client.post(
            url,
            {
                "form_type": "add_holiday",
                "holiday_date": hol_unused.isoformat(),
                "holiday_name": "Unused Holiday",
                "source_file": hf.pk,
            },
        )
        self.client.post(
            url,
            {
                "form_type": "add_holiday",
                "holiday_date": hol_used.isoformat(),
                "holiday_name": "Used Holiday",
                "source_file": hf.pk,
            },
        )
        h_unused = Holiday.objects.get(holiday_date=hol_unused)
        h_used = Holiday.objects.get(holiday_date=hol_used)

        # Create CR on h_used -> deleting h_used must be blocked
        Attendance.objects.create(employee=self.emp, att_date=hol_used, shift=self.s1)
        CRRequest.objects.create(
            employee=self.emp,
            holiday_date=hol_used,
            holiday_month=hol_used.strftime("%Y-%m"),
            shift=self.s1,
        )
        self.client.post(reverse("portal:admin_holiday_delete", args=[h_used.pk]))
        self.assertTrue(Holiday.objects.filter(pk=h_used.pk).exists())

        # Deleting unused holiday succeeds
        self.client.post(reverse("portal:admin_holiday_delete", args=[h_unused.pk]))
        self.assertFalse(Holiday.objects.filter(pk=h_unused.pk).exists())

    def test_admin_cr_and_redemption_full_lifecycle_and_redecision_blocked(self):
        hf = HolidayFile.objects.create(
            file_name="cal.pdf", uploaded_by=self.admin, file_data=b"%PDF-1.4 cal"
        )
        hol_date = timezone.localdate() - timedelta(days=2)
        Holiday.objects.create(holiday_date=hol_date, holiday_name="Republic Day", source_file=hf)
        Attendance.objects.create(employee=self.emp, att_date=hol_date, shift=self.s1)
        cr = CRRequest.objects.create(
            employee=self.emp,
            holiday_date=hol_date,
            holiday_month=hol_date.strftime("%Y-%m"),
            shift=self.s1,
        )

        self.client.login(username="admin_a", password="Password123!")

        # Approve CR -> CREDITED
        self.client.post(
            reverse("portal:admin_cr_decide", args=[cr.pk]),
            {"action": "approve", "admin_remark": "Verified holiday shift"},
        )
        cr.refresh_from_db()
        self.assertEqual(cr.status, CRRequest.Status.CREDITED)
        self.assertEqual(cr.credited_month, hol_date.strftime("%Y-%m"))
        self.assertEqual(cr.admin_remark, "Verified holiday shift")
        self.assertIsNotNone(cr.decided_at)

        # Re-deciding already decided CR does not alter status
        self.client.post(
            reverse("portal:admin_cr_decide", args=[cr.pk]),
            {"action": "reject", "admin_remark": "Try overwrite"},
        )
        cr.refresh_from_db()
        self.assertEqual(cr.status, CRRequest.Status.CREDITED)

        # Employee submits first redemption -> Admin rejects -> CR remains CREDITED
        redeem_date_1 = hol_date + timedelta(days=10)
        red1 = CRRedemption.objects.create(
            employee=self.emp,
            cr_request=cr,
            redeem_month=cr.credited_month,
            from_date=redeem_date_1,
            to_date=redeem_date_1,
        )
        # Admin page displays which credited month is being redeemed
        red_page = self.client.get(reverse("portal:admin_cr_redemption_manage"))
        self.assertContains(red_page, cr.credited_month)

        self.client.post(
            reverse("portal:admin_cr_redemption_decide", args=[red1.pk]),
            {"action": "reject", "admin_remark": "Team busy on that day"},
        )
        red1.refresh_from_db()
        cr.refresh_from_db()
        self.assertEqual(red1.status, CRRedemption.Status.REJECTED)
        self.assertEqual(cr.status, CRRequest.Status.CREDITED)

        # Employee submits second redemption -> Admin approves -> BOTH become REDEEMED
        redeem_date_2 = hol_date + timedelta(days=20)
        red2 = CRRedemption.objects.create(
            employee=self.emp,
            cr_request=cr,
            redeem_month=cr.credited_month,
            from_date=redeem_date_2,
            to_date=redeem_date_2,
        )
        self.client.post(
            reverse("portal:admin_cr_redemption_decide", args=[red2.pk]),
            {"action": "approve", "admin_remark": "Approved comp-off"},
        )
        red2.refresh_from_db()
        cr.refresh_from_db()
        self.assertEqual(red2.status, CRRedemption.Status.REDEEMED)
        self.assertEqual(cr.status, CRRequest.Status.REDEEMED)

        # Admin All CRs page shows credited_month and redeemed_month
        cr_page = self.client.get(reverse("portal:admin_cr_manage"))
        self.assertContains(cr_page, cr.credited_month)
        self.assertContains(cr_page, redeem_date_2.strftime("%Y-%m"))
        self.assertContains(cr_page, "REDEEMED")

    def test_admin_leave_approval_and_redecision_blocked(self):
        today = timezone.localdate()
        leave = LeaveRequest.objects.create(
            employee=self.emp,
            leave_type=LeaveRequest.LeaveType.MEDICAL_LEAVE,
            from_date=today,
            to_date=today + timedelta(days=2),
        )
        self.client.login(username="admin_a", password="Password123!")

        self.client.post(
            reverse("portal:admin_leave_decide", args=[leave.pk]),
            {"action": "approve", "admin_remark": "Get well soon"},
        )
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveRequest.Status.APPROVED)
        self.assertEqual(leave.admin_remark, "Get well soon")
        self.assertIsNotNone(leave.decided_at)

        # Re-deciding blocked
        self.client.post(
            reverse("portal:admin_leave_decide", args=[leave.pk]),
            {"action": "reject", "admin_remark": "Too late"},
        )
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveRequest.Status.APPROVED)

    def test_admin_night_allowance_approval_rejection_and_redecision_blocked(self):
        today = timezone.localdate()
        s3 = Shift.objects.get(shift_code="S3")
        Attendance.objects.create(employee=self.emp, att_date=today, shift=s3)
        Attendance.objects.create(
            employee=self.emp, att_date=today - timedelta(days=1), shift=s3
        )
        na1 = NightAllowanceRequest.objects.create(
            employee=self.emp,
            night_date=today,
            night_month=today.strftime("%Y-%m"),
            shift=s3,
        )
        na2 = NightAllowanceRequest.objects.create(
            employee=self.emp,
            night_date=today - timedelta(days=1),
            night_month=(today - timedelta(days=1)).strftime("%Y-%m"),
            shift=s3,
        )

        self.client.login(username="admin_a", password="Password123!")

        self.client.post(
            reverse("portal:admin_night_allowance_decide", args=[na1.pk]),
            {"action": "approve", "admin_remark": "Verified S3 night duty"},
        )
        na1.refresh_from_db()
        self.assertEqual(na1.status, NightAllowanceRequest.Status.APPROVED)
        self.assertEqual(na1.admin_remark, "Verified S3 night duty")
        self.assertIsNotNone(na1.decided_at)

        # Re-decision blocked
        self.client.post(
            reverse("portal:admin_night_allowance_decide", args=[na1.pk]),
            {"action": "reject", "admin_remark": "Overwrite attempt"},
        )
        na1.refresh_from_db()
        self.assertEqual(na1.status, NightAllowanceRequest.Status.APPROVED)

        # Reject second request
        self.client.post(
            reverse("portal:admin_night_allowance_decide", args=[na2.pk]),
            {"action": "reject", "admin_remark": "Duplicate claim"},
        )
        na2.refresh_from_db()
        self.assertEqual(na2.status, NightAllowanceRequest.Status.REJECTED)
        self.assertEqual(na2.admin_remark, "Duplicate claim")
