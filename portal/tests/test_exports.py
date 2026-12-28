from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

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
from portal.services import (
    decide_cr_redemption,
    decide_cr_request,
    decide_leave_request,
    decide_night_allowance_request,
)

User = get_user_model()


class AdminExportsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_exp", password="Password123!", role=User.Role.ADMIN
        )
        self.emp1 = User.objects.create_user(
            username="alice", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.emp2 = User.objects.create_user(
            username="bob", password="Password123!", role=User.Role.EMPLOYEE
        )
        self.s1 = Shift.objects.get(shift_code="S1")
        self.s3 = Shift.objects.get(shift_code="S3")
        self.hf = HolidayFile.objects.create(
            file_name="cal_2026.pdf",
            uploaded_by=self.admin,
            file_data=b"%PDF-1.4 cal",
        )
        self.today = timezone.localdate()
        self.hol_date = self.today - timedelta(days=2)
        Holiday.objects.create(
            holiday_date=self.hol_date,
            holiday_name="Company Day",
            source_file=self.hf,
        )

        # Attendance records for both employees
        Attendance.objects.create(employee=self.emp1, att_date=self.hol_date, shift=self.s1)
        Attendance.objects.create(employee=self.emp2, att_date=self.today, shift=self.s3)

        # CR Request + Redemption for alice (with XML chars & Excel formula prefix in remark)
        cr = CRRequest.objects.create(
            employee=self.emp1,
            holiday_date=self.hol_date,
            holiday_month=self.hol_date.strftime("%Y-%m"),
            shift=self.s1,
        )
        cr = decide_cr_request(cr.pk, "approve", '=SUM(A1:A2) & <tag> "ok"')
        red = CRRedemption.objects.create(
            employee=self.emp1,
            cr_request=cr,
            redeem_month=cr.credited_month,
            from_date=self.today + timedelta(days=5),
            to_date=self.today + timedelta(days=5),
        )
        decide_cr_redemption(red.pk, "approve", "Approved comp-off")

        # Leave Request for bob
        lv = LeaveRequest.objects.create(
            employee=self.emp2,
            leave_type=LeaveRequest.LeaveType.PAID_LEAVE,
            from_date=self.today + timedelta(days=10),
            to_date=self.today + timedelta(days=12),
        )
        decide_leave_request(lv.pk, "approve", "Enjoy leave")

        # Night Allowance Request for bob (S3 Night on today)
        na = NightAllowanceRequest.objects.create(
            employee=self.emp2,
            night_date=self.today,
            night_month=self.today.strftime("%Y-%m"),
            shift=self.s3,
        )
        decide_night_allowance_request(na.pk, "approve", "Night duty verified")

    def test_rbac_on_export_view_and_downloads(self):
        urls = [
            reverse("portal:admin_exports"),
            reverse("portal:admin_export_download", args=["all", "pdf"]),
            reverse("portal:admin_export_download", args=["attendance", "excel"]),
            reverse("portal:admin_export_download", args=["cr", "pdf"]),
            reverse("portal:admin_export_download", args=["leave", "excel"]),
            reverse("portal:admin_export_download", args=["night_allowance", "pdf"]),
            reverse("portal:admin_export_download", args=["night_allowance", "excel"]),
        ]

        # Anonymous redirects to login
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse("accounts:login"), resp["Location"])

        # Employee receives 403
        self.client.login(username="alice", password="Password123!")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)

        # Admin receives 200
        self.client.login(username="admin_exp", password="Password123!")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_admin_exports_view_renders_all_sections_and_filters(self):
        self.client.login(username="admin_exp", password="Password123!")
        url = reverse("portal:admin_exports")

        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Section 1: Attendance")
        self.assertContains(resp, "Section 2: Compensatory Leave")
        self.assertContains(resp, "Section 3: Leave Requests")
        self.assertContains(resp, "Section 4: Night Allowance Requests")
        self.assertContains(resp, "alice")
        self.assertContains(resp, "bob")

        # Filter by employee=alice
        resp_alice = self.client.get(url, {"employee": self.emp1.pk})
        self.assertEqual(resp_alice.status_code, 200)
        self.assertEqual(resp_alice.context["attendances"].count(), 1)
        self.assertEqual(resp_alice.context["cr_requests"].count(), 1)
        self.assertEqual(resp_alice.context["cr_redemptions"].count(), 1)
        self.assertEqual(resp_alice.context["leave_requests"].count(), 0)
        self.assertEqual(resp_alice.context["night_allowances"].count(), 0)

        # Invalid date range (to_date < from_date) shows form error
        bad_resp = self.client.get(
            url,
            {
                "from_date": (self.today + timedelta(days=5)).isoformat(),
                "to_date": self.today.isoformat(),
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertTrue(bad_resp.context["form"].errors)

    def test_invalid_section_format_or_filter_returns_error(self):
        self.client.login(username="admin_exp", password="Password123!")

        self.assertEqual(
            self.client.get(
                reverse("portal:admin_export_download", args=["unknown", "pdf"])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("portal:admin_export_download", args=["all", "csv"])
            ).status_code,
            404,
        )
        bad_dl = self.client.get(
            reverse("portal:admin_export_download", args=["all", "excel"]),
            {
                "from_date": (self.today + timedelta(days=5)).isoformat(),
                "to_date": self.today.isoformat(),
            },
        )
        self.assertEqual(bad_dl.status_code, 400)

    def test_pdf_downloads_all_and_individual_sections_including_xml_chars_and_empty(self):
        self.client.login(username="admin_exp", password="Password123!")

        for section in ("all", "attendance", "cr", "leave", "night_allowance"):
            resp = self.client.get(
                reverse("portal:admin_export_download", args=[section, "pdf"])
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "application/pdf")
            self.assertIn("attachment;", resp["Content-Disposition"])
            self.assertTrue(resp.content.startswith(b"%PDF-"))

        # Empty filtered dataset still produces valid PDF
        empty_resp = self.client.get(
            reverse("portal:admin_export_download", args=["all", "pdf"]),
            {"from_date": "2020-01-01", "to_date": "2020-01-31"},
        )
        self.assertEqual(empty_resp.status_code, 200)
        self.assertTrue(empty_resp.content.startswith(b"%PDF-"))

    def test_excel_downloads_sheets_data_filters_and_formula_neutralization(self):
        self.client.login(username="admin_exp", password="Password123!")

        # All sections combined -> 5 sheets
        resp_all = self.client.get(
            reverse("portal:admin_export_download", args=["all", "excel"])
        )
        self.assertEqual(resp_all.status_code, 200)
        self.assertEqual(
            resp_all["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        wb_all = load_workbook(BytesIO(resp_all.content))
        self.assertEqual(
            wb_all.sheetnames,
            [
                "Attendance_Shift",
                "CR_Requests",
                "CR_Redemptions",
                "Leave_Requests",
                "Night_Allowances",
            ],
        )
        # 1 header + 2 attendance rows
        self.assertEqual(wb_all["Attendance_Shift"].max_row, 3)
        # Verify formula injection neutralization on CR_Requests admin_remark (col 8, row 2)
        cr_remark = wb_all["CR_Requests"].cell(row=2, column=8).value
        self.assertEqual(cr_remark, '\'=SUM(A1:A2) & <tag> "ok"')
        # Verify Leave_Requests has bob's 3-day paid leave
        self.assertEqual(wb_all["Leave_Requests"].cell(row=2, column=1).value, "bob")
        self.assertEqual(wb_all["Leave_Requests"].cell(row=2, column=5).value, "3")

        # Per-section Excel sheet verification
        wb_att = load_workbook(
            BytesIO(
                self.client.get(
                    reverse("portal:admin_export_download", args=["attendance", "excel"])
                ).content
            )
        )
        self.assertEqual(wb_att.sheetnames, ["Attendance_Shift"])

        wb_cr = load_workbook(
            BytesIO(
                self.client.get(
                    reverse("portal:admin_export_download", args=["cr", "excel"])
                ).content
            )
        )
        self.assertEqual(wb_cr.sheetnames, ["CR_Requests", "CR_Redemptions"])

        wb_leave = load_workbook(
            BytesIO(
                self.client.get(
                    reverse("portal:admin_export_download", args=["leave", "excel"]),
                    {"employee": self.emp1.pk},
                ).content
            )
        )
        self.assertEqual(wb_leave.sheetnames, ["Leave_Requests"])
        # alice has 0 leaves -> header row only
        self.assertEqual(wb_leave["Leave_Requests"].max_row, 1)

        wb_na = load_workbook(
            BytesIO(
                self.client.get(
                    reverse("portal:admin_export_download", args=["night_allowance", "excel"])
                ).content
            )
        )
        self.assertEqual(wb_na.sheetnames, ["Night_Allowances"])
        self.assertEqual(wb_na["Night_Allowances"].max_row, 2)
        self.assertEqual(wb_na["Night_Allowances"].cell(row=2, column=1).value, "bob")
        self.assertEqual(wb_na["Night_Allowances"].cell(row=2, column=5).value, "APPROVED")
