from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import Attendance, CRRedemption, CRRequest, LeaveRequest, NightAllowanceRequest

VALID_SECTIONS = ("all", "attendance", "cr", "leave", "night_allowance")
VALID_FORMATS = ("pdf", "excel")

_EXCEL_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def get_filtered_export_data(
    employee=None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    attendances = Attendance.objects.select_related("employee", "shift").order_by(
        "-att_date", "employee__username"
    )
    cr_requests = (
        CRRequest.objects.select_related("employee", "shift")
        .prefetch_related("redemptions")
        .order_by("-holiday_date", "employee__username")
    )
    cr_redemptions = CRRedemption.objects.select_related("employee", "cr_request").order_by(
        "-from_date", "employee__username"
    )
    leave_requests = LeaveRequest.objects.select_related("employee").order_by(
        "-from_date", "employee__username"
    )
    night_allowances = NightAllowanceRequest.objects.select_related("employee", "shift").order_by(
        "-night_date", "employee__username"
    )

    if employee is not None:
        attendances = attendances.filter(employee=employee)
        cr_requests = cr_requests.filter(employee=employee)
        cr_redemptions = cr_redemptions.filter(employee=employee)
        leave_requests = leave_requests.filter(employee=employee)
        night_allowances = night_allowances.filter(employee=employee)

    if from_date is not None:
        attendances = attendances.filter(att_date__gte=from_date)
        cr_requests = cr_requests.filter(holiday_date__gte=from_date)
        cr_redemptions = cr_redemptions.filter(to_date__gte=from_date)
        leave_requests = leave_requests.filter(to_date__gte=from_date)
        night_allowances = night_allowances.filter(night_date__gte=from_date)

    if to_date is not None:
        attendances = attendances.filter(att_date__lte=to_date)
        cr_requests = cr_requests.filter(holiday_date__lte=to_date)
        cr_redemptions = cr_redemptions.filter(from_date__lte=to_date)
        leave_requests = leave_requests.filter(from_date__lte=to_date)
        night_allowances = night_allowances.filter(night_date__lte=to_date)

    return {
        "attendances": attendances,
        "cr_requests": cr_requests,
        "cr_redemptions": cr_redemptions,
        "leave_requests": leave_requests,
        "night_allowances": night_allowances,
    }


def _safe_excel_value(val):
    if isinstance(val, str) and val and val[0] in _EXCEL_FORMULA_PREFIXES:
        return f"'{val}"
    return val


def _fmt_dt(dt) -> str:
    if not dt:
        return "-"
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


def _build_section_tables(section: str, data: dict) -> list[dict]:
    sections: list[dict] = []

    if section in ("all", "attendance"):
        att_rows = [
            [
                att.employee.username,
                att.att_date.strftime("%Y-%m-%d"),
                att.shift.shift_code,
                att.shift.shift_name,
                att.in_time.strftime("%H:%M"),
                att.out_time.strftime("%H:%M"),
                att.status,
                _fmt_dt(att.marked_at),
            ]
            for att in data["attendances"]
        ]
        sections.append(
            {
                "sheet_name": "Attendance_Shift",
                "title": "Attendance & Shift",
                "headers": [
                    "Employee",
                    "Date",
                    "Shift Code",
                    "Shift Name",
                    "In Time",
                    "Out Time",
                    "Status",
                    "Marked At",
                ],
                "rows": att_rows,
            }
        )

    if section in ("all", "cr"):
        cr_req_rows = [
            [
                cr.employee.username,
                cr.holiday_date.strftime("%Y-%m-%d"),
                cr.holiday_month,
                f"{cr.shift.shift_code} {cr.shift.shift_name}",
                cr.status,
                cr.credited_month or "-",
                cr.redeemed_month_display or "-",
                cr.admin_remark or "-",
                _fmt_dt(cr.decided_at),
            ]
            for cr in data["cr_requests"]
        ]
        sections.append(
            {
                "sheet_name": "CR_Requests",
                "title": "CR Requests (Earned)",
                "headers": [
                    "Employee",
                    "Holiday Date",
                    "Holiday Month",
                    "Shift",
                    "Status",
                    "Credited Month",
                    "Redeemed Month",
                    "Admin Remark",
                    "Decision Date",
                ],
                "rows": cr_req_rows,
            }
        )

        cr_red_rows = [
            [
                red.employee.username,
                red.redeem_month,
                red.cr_request.holiday_date.strftime("%Y-%m-%d"),
                red.from_date.strftime("%Y-%m-%d"),
                red.to_date.strftime("%Y-%m-%d"),
                red.status,
                red.admin_remark or "-",
                _fmt_dt(red.decided_at),
            ]
            for red in data["cr_redemptions"]
        ]
        sections.append(
            {
                "sheet_name": "CR_Redemptions",
                "title": "CR Redemptions",
                "headers": [
                    "Employee",
                    "Credited Month Used",
                    "Holiday Date Earned",
                    "From Date",
                    "To Date",
                    "Status",
                    "Admin Remark",
                    "Decision Date",
                ],
                "rows": cr_red_rows,
            }
        )

    if section in ("all", "leave"):
        leave_rows = [
            [
                lv.employee.username,
                lv.get_leave_type_display(),
                lv.from_date.strftime("%Y-%m-%d"),
                lv.to_date.strftime("%Y-%m-%d"),
                str(lv.total_days),
                lv.status,
                lv.admin_remark or "-",
                _fmt_dt(lv.decided_at),
            ]
            for lv in data["leave_requests"]
        ]
        sections.append(
            {
                "sheet_name": "Leave_Requests",
                "title": "Leave Requests",
                "headers": [
                    "Employee",
                    "Leave Type",
                    "From Date",
                    "To Date",
                    "Days",
                    "Status",
                    "Admin Remark",
                    "Decision Date",
                ],
                "rows": leave_rows,
            }
        )

    if section in ("all", "night_allowance"):
        na_rows = [
            [
                na.employee.username,
                na.night_date.strftime("%Y-%m-%d"),
                na.night_month,
                f"{na.shift.shift_code} {na.shift.shift_name}",
                na.status,
                na.admin_remark or "-",
                _fmt_dt(na.decided_at),
            ]
            for na in data["night_allowances"]
        ]
        sections.append(
            {
                "sheet_name": "Night_Allowances",
                "title": "Night Allowance Requests",
                "headers": [
                    "Employee",
                    "Night Date",
                    "Month",
                    "Shift",
                    "Status",
                    "Admin Remark",
                    "Decision Date",
                ],
                "rows": na_rows,
            }
        )

    return sections


def generate_export_pdf(section: str, data: dict, filter_summary: str = "") -> bytes:
    buffer = io.BytesIO()
    page_size = landscape(A4)
    margin = 12 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
    )

    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "ExportCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
    )
    header_style = ParagraphStyle(
        "ExportHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
    )

    story = [
        Paragraph(
            escape(f"IPMPL NOC AMS — Report ({section.upper()})"),
            styles["Title"],
        ),
        Paragraph(
            escape(
                f"Generated: {timezone.localtime().strftime('%Y-%m-%d %H:%M')}"
                + (f" | Filters: {filter_summary}" if filter_summary else "")
            ),
            styles["Normal"],
        ),
        Spacer(1, 6 * mm),
    ]

    printable_width = page_size[0] - (2 * margin)
    for sec in _build_section_tables(section, data):
        story.append(Paragraph(escape(sec["title"]), styles["Heading2"]))
        story.append(Spacer(1, 2 * mm))

        if not sec["rows"]:
            story.append(Paragraph("No records found.", styles["Normal"]))
            story.append(Spacer(1, 5 * mm))
            continue

        col_count = len(sec["headers"])
        col_widths = [printable_width / col_count] * col_count
        table_data = [[Paragraph(escape(h), header_style) for h in sec["headers"]]]
        for row in sec["rows"]:
            table_data.append([Paragraph(escape(str(val)), cell_style) for val in row])

        table = Table(table_data, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 6 * mm))

    doc.build(story)
    return buffer.getvalue()


def generate_export_excel(section: str, data: dict) -> bytes:
    wb = Workbook()
    default_sheet = wb.active
    wb.remove(default_sheet)

    bold_font = Font(bold=True)
    for sec in _build_section_tables(section, data):
        ws = wb.create_sheet(title=sec["sheet_name"])
        ws.append(sec["headers"])
        for cell in ws[1]:
            cell.font = bold_font
        ws.freeze_panes = "A2"

        for row in sec["rows"]:
            ws.append([_safe_excel_value(val) for val in row])

        for idx, header in enumerate(sec["headers"], start=1):
            max_len = len(str(header))
            for row in sec["rows"]:
                val_len = len(str(row[idx - 1]))
                if val_len > max_len:
                    max_len = val_len
            ws.column_dimensions[get_column_letter(idx)].width = min(max_len + 4, 40)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
