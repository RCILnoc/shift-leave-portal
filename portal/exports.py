from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

from django.contrib.auth import get_user_model
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    LeaveRequest,
    NightAllowanceRequest,
)

User = get_user_model()

VALID_SECTIONS = (
    "all",
    "employee_summary",
    "attendance",
    "cr_requests",
    "cr_redemptions",
    "cr",
    "leave",
    "night_allowance",
)
VALID_FORMATS = ("pdf", "excel")

_SECTION_TITLES = {
    "all": "Complete All-Employee Report (All Sections)",
    "employee_summary": "All Employees Consolidated Summary",
    "attendance": "Attendance & Shift Report",
    "cr_requests": "CR Requests (Earned) Report",
    "cr_redemptions": "CR Redemptions Report",
    "cr": "Compensatory Leave (CR) Report",
    "leave": "Leave Requests Report",
    "night_allowance": "Night Allowance Requests Report",
}

_EXCEL_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def build_employee_summary(data: dict, employee=None) -> tuple[list[dict], dict]:
    if employee is not None:
        employees = [employee]
    else:
        employees = list(
            User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
        )

    rows_by_id: dict[int, dict] = {}
    for emp in employees:
        rows_by_id[emp.pk] = {
            "employee_id": emp.pk,
            "username": emp.username,
            "full_name": emp.get_full_name().strip() or "-",
            "is_active": emp.is_active,
            "total_present": 0,
            "s1_count": 0,
            "s2_count": 0,
            "s3_count": 0,
            "s4_count": 0,
            "cr_earned": 0,
            "cr_pending": 0,
            "cr_redeemed": 0,
            "leave_approved_days": 0,
            "leave_pending_count": 0,
            "na_approved": 0,
            "na_pending": 0,
        }

    for att in data["attendances"]:
        row = rows_by_id.get(att.employee_id)
        if row is None:
            continue
        row["total_present"] += 1
        code = att.shift.shift_code
        if code == "S1":
            row["s1_count"] += 1
        elif code == "S2":
            row["s2_count"] += 1
        elif code == "S3":
            row["s3_count"] += 1
        elif code == "S4":
            row["s4_count"] += 1

    for cr in data["cr_requests"]:
        row = rows_by_id.get(cr.employee_id)
        if row is None:
            continue
        if cr.status in (CRRequest.Status.CREDITED, CRRequest.Status.REDEEMED):
            row["cr_earned"] += 1
        elif cr.status == CRRequest.Status.PENDING:
            row["cr_pending"] += 1

    for red in data["cr_redemptions"]:
        row = rows_by_id.get(red.employee_id)
        if row is None:
            continue
        if red.status == CRRedemption.Status.REDEEMED:
            row["cr_redeemed"] += 1

    for lv in data["leave_requests"]:
        row = rows_by_id.get(lv.employee_id)
        if row is None:
            continue
        if lv.status == LeaveRequest.Status.APPROVED:
            row["leave_approved_days"] += lv.total_days
        elif lv.status == LeaveRequest.Status.PENDING:
            row["leave_pending_count"] += 1

    for na in data["night_allowances"]:
        row = rows_by_id.get(na.employee_id)
        if row is None:
            continue
        if na.status == NightAllowanceRequest.Status.APPROVED:
            row["na_approved"] += 1
        elif na.status == NightAllowanceRequest.Status.PENDING:
            row["na_pending"] += 1

    summary_rows = list(rows_by_id.values())
    totals = {
        "employee_count": len(summary_rows),
        "total_present": sum(r["total_present"] for r in summary_rows),
        "s1_count": sum(r["s1_count"] for r in summary_rows),
        "s2_count": sum(r["s2_count"] for r in summary_rows),
        "s3_count": sum(r["s3_count"] for r in summary_rows),
        "s4_count": sum(r["s4_count"] for r in summary_rows),
        "cr_earned": sum(r["cr_earned"] for r in summary_rows),
        "cr_pending": sum(r["cr_pending"] for r in summary_rows),
        "cr_redeemed": sum(r["cr_redeemed"] for r in summary_rows),
        "leave_approved_days": sum(r["leave_approved_days"] for r in summary_rows),
        "leave_pending_count": sum(r["leave_pending_count"] for r in summary_rows),
        "na_approved": sum(r["na_approved"] for r in summary_rows),
        "na_pending": sum(r["na_pending"] for r in summary_rows),
    }
    return summary_rows, totals


def get_filtered_export_data(
    employee=None,
    from_date: date | None = None,
    to_date: date | None = None,
    shift=None,
    status: str = "",
    leave_type: str = "",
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

    if shift is not None:
        attendances = attendances.filter(shift=shift)
        cr_requests = cr_requests.filter(shift=shift)
        night_allowances = night_allowances.filter(shift=shift)

    if status:
        cr_requests = cr_requests.filter(status=status)
        cr_redemptions = cr_redemptions.filter(status=status)
        leave_requests = leave_requests.filter(status=status)
        night_allowances = night_allowances.filter(status=status)

    if leave_type:
        leave_requests = leave_requests.filter(leave_type=leave_type)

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

    base_data = {
        "attendances": attendances,
        "cr_requests": cr_requests,
        "cr_redemptions": cr_redemptions,
        "leave_requests": leave_requests,
        "night_allowances": night_allowances,
    }
    summary_rows, summary_totals = build_employee_summary(base_data, employee=employee)
    base_data["employee_summary"] = summary_rows
    base_data["employee_summary_totals"] = summary_totals
    return base_data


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

    if section in ("all", "employee_summary"):
        summary_rows = data.get("employee_summary", [])
        totals = data.get("employee_summary_totals", {})
        emp_rows = [
            [
                r["username"],
                r["full_name"],
                "Active" if r["is_active"] else "Inactive",
                str(r["total_present"]),
                str(r["s1_count"]),
                str(r["s2_count"]),
                str(r["s3_count"]),
                str(r["s4_count"]),
                str(r["cr_earned"]),
                str(r["cr_pending"]),
                str(r["cr_redeemed"]),
                str(r["leave_approved_days"]),
                str(r["leave_pending_count"]),
                str(r["na_approved"]),
                str(r["na_pending"]),
            ]
            for r in summary_rows
        ]
        if emp_rows:
            emp_rows.append(
                [
                    "TOTAL",
                    f"{totals.get('employee_count', len(summary_rows))} Employee(s)",
                    "-",
                    str(totals.get("total_present", 0)),
                    str(totals.get("s1_count", 0)),
                    str(totals.get("s2_count", 0)),
                    str(totals.get("s3_count", 0)),
                    str(totals.get("s4_count", 0)),
                    str(totals.get("cr_earned", 0)),
                    str(totals.get("cr_pending", 0)),
                    str(totals.get("cr_redeemed", 0)),
                    str(totals.get("leave_approved_days", 0)),
                    str(totals.get("leave_pending_count", 0)),
                    str(totals.get("na_approved", 0)),
                    str(totals.get("na_pending", 0)),
                ]
            )
        sections.append(
            {
                "sheet_name": "Employee_Summary",
                "title": "All Employees Consolidated Summary",
                "headers": [
                    "Employee",
                    "Full Name",
                    "Status",
                    "Present",
                    "S1",
                    "S2",
                    "S3 Night",
                    "S4",
                    "CR Earned",
                    "CR Pend",
                    "CR Redm",
                    "Leave Days",
                    "Leave Pend",
                    "NA Appr",
                    "NA Pend",
                ],
                "weights": [1.5, 1.8, 0.9, 0.75, 0.55, 0.55, 0.75, 0.55, 0.75, 0.7, 0.75, 0.8, 0.75, 0.75, 0.7],
                "rows": emp_rows,
                "has_total_row": bool(emp_rows),
            }
        )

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
                "weights": [1.5, 1.1, 0.85, 1.1, 0.8, 0.8, 0.9, 1.35],
                "rows": att_rows,
                "has_total_row": False,
            }
        )

    if section in ("all", "cr_requests", "cr"):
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
                "weights": [1.3, 1.0, 0.95, 1.15, 0.9, 0.95, 0.95, 1.8, 1.2],
                "rows": cr_req_rows,
                "has_total_row": False,
            }
        )

    if section in ("all", "cr_redemptions", "cr"):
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
                "weights": [1.3, 1.1, 1.1, 1.0, 1.0, 0.9, 1.9, 1.2],
                "rows": cr_red_rows,
                "has_total_row": False,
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
                "weights": [1.35, 1.2, 1.0, 1.0, 0.65, 0.9, 2.0, 1.25],
                "rows": leave_rows,
                "has_total_row": False,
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
                "weights": [1.4, 1.05, 0.9, 1.2, 0.95, 2.1, 1.3],
                "rows": na_rows,
                "has_total_row": False,
            }
        )

    return sections


def _draw_pdf_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(12 * mm, 7 * mm, "MPLS NOC AMS — RailTel Attendance, Shift, Leave & Allowance Report")
    canvas.drawRightString(doc.pagesize[0] - 12 * mm, 7 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_export_pdf(section: str, data: dict, filter_summary: str = "") -> bytes:
    buffer = io.BytesIO()
    page_size = landscape(A4)
    margin = 12 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    navy_dark = colors.HexColor("#10243d")
    navy_mid = colors.HexColor("#163357")
    zebra_bg = colors.HexColor("#f8fafc")
    total_bg = colors.HexColor("#e2e8f0")
    border_clr = colors.HexColor("#cbd5e1")

    banner_title_style = ParagraphStyle(
        "BannerTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=colors.white,
    )
    banner_sub_style = ParagraphStyle(
        "BannerSub",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#cbd5e1"),
    )
    sec_heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=13,
        textColor=navy_dark,
        spaceBefore=4,
        spaceAfter=4,
    )
    header_style = ParagraphStyle(
        "ExportHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white,
    )
    cell_style = ParagraphStyle(
        "ExportCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#0f172a"),
    )
    total_cell_style = ParagraphStyle(
        "ExportTotalCell",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )
    kpi_label_style = ParagraphStyle(
        "KpiLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#475569"),
    )
    kpi_val_style = ParagraphStyle(
        "KpiVal",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=13,
        textColor=navy_dark,
    )

    printable_width = page_size[0] - (2 * margin)
    section_title = _SECTION_TITLES.get(section, f"Report ({section.upper()})")
    generated_str = timezone.localtime().strftime("%Y-%m-%d %H:%M")
    subtitle_line = f"Generated: {generated_str}" + (
        f"  |  Scope: {filter_summary}" if filter_summary else ""
    )

    banner_table = Table(
        [
            [Paragraph(escape(f"MPLS NOC AMS — {section_title}"), banner_title_style)],
            [Paragraph(escape(subtitle_line), banner_sub_style)],
        ],
        colWidths=[printable_width],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), navy_dark),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 1),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )

    totals = data.get("employee_summary_totals", {})
    kpi_items = [
        ("Employees", str(totals.get("employee_count", len(data.get("employee_summary", []))))),
        ("Attendances", str(totals.get("total_present", 0))),
        ("S3 Night Shifts", str(totals.get("s3_count", 0))),
        ("CR Earned / Pend", f"{totals.get('cr_earned', 0)} / {totals.get('cr_pending', 0)}"),
        ("CR Redeemed", str(totals.get("cr_redeemed", 0))),
        ("Leave Appr (Days)", str(totals.get("leave_approved_days", 0))),
        ("NA Appr / Pend", f"{totals.get('na_approved', 0)} / {totals.get('na_pending', 0)}"),
    ]
    kpi_table = Table(
        [
            [Paragraph(escape(lbl), kpi_label_style) for lbl, _ in kpi_items],
            [Paragraph(escape(val), kpi_val_style) for _, val in kpi_items],
        ],
        colWidths=[printable_width / len(kpi_items)] * len(kpi_items),
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), zebra_bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border_clr),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, border_clr),
                ("TOPPADDING", (0, 0), (-1, 0), 5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story = [banner_table, Spacer(1, 3 * mm), kpi_table, Spacer(1, 5 * mm)]

    for sec in _build_section_tables(section, data):
        row_count = len(sec["rows"]) - (1 if sec.get("has_total_row") and sec["rows"] else 0)
        story.append(
            Paragraph(escape(f"{sec['title']} ({row_count} record(s))"), sec_heading_style)
        )

        if not sec["rows"]:
            story.append(Paragraph("No records found for the selected filters.", cell_style))
            story.append(Spacer(1, 5 * mm))
            continue

        weights = sec.get("weights") or [1.0] * len(sec["headers"])
        total_w = sum(weights)
        col_widths = [printable_width * (w / total_w) for w in weights]

        table_data = [[Paragraph(escape(h), header_style) for h in sec["headers"]]]
        last_idx = len(sec["rows"]) - 1
        has_total = bool(sec.get("has_total_row"))
        for idx, row in enumerate(sec["rows"]):
            style_to_use = total_cell_style if (has_total and idx == last_idx) else cell_style
            table_data.append([Paragraph(escape(str(val)), style_to_use) for val in row])

        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), navy_mid),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, zebra_bg]),
            ("GRID", (0, 0), (-1, -1), 0.4, border_clr),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
        if has_total:
            style_cmds.append(("BACKGROUND", (0, -1), (-1, -1), total_bg))
            style_cmds.append(("LINEABOVE", (0, -1), (-1, -1), 1.0, navy_dark))

        table = Table(table_data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle(style_cmds))
        story.append(table)
        story.append(Spacer(1, 6 * mm))

    doc.build(story, onFirstPage=_draw_pdf_footer, onLaterPages=_draw_pdf_footer)
    return buffer.getvalue()


def generate_export_excel(section: str, data: dict) -> bytes:
    wb = Workbook()
    default_sheet = wb.active
    wb.remove(default_sheet)

    header_fill = PatternFill(fill_type="solid", fgColor="10243D")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    zebra_fill = PatternFill(fill_type="solid", fgColor="F8FAFC")
    total_fill = PatternFill(fill_type="solid", fgColor="E2E8F0")
    total_font = Font(bold=True, color="0F172A", size=10)
    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    for sec in _build_section_tables(section, data):
        ws = wb.create_sheet(title=sec["sheet_name"])
        ws.append(sec["headers"])
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(vertical="center")
            cell.border = cell_border
        ws.row_dimensions[1].height = 22
        ws.freeze_panes = "A2"

        last_row_idx = len(sec["rows"]) - 1
        has_total = bool(sec.get("has_total_row"))
        for idx, row in enumerate(sec["rows"]):
            ws.append([_safe_excel_value(val) for val in row])
            excel_row = idx + 2
            is_total_row = has_total and idx == last_row_idx
            for cell in ws[excel_row]:
                cell.border = cell_border
                if is_total_row:
                    cell.fill = total_fill
                    cell.font = total_font
                elif idx % 2 == 1:
                    cell.fill = zebra_fill

        if sec["rows"]:
            last_col = get_column_letter(len(sec["headers"]))
            ws.auto_filter.ref = f"A1:{last_col}{len(sec['rows']) + 1}"

        for idx, header in enumerate(sec["headers"], start=1):
            max_len = len(str(header))
            for row in sec["rows"]:
                val_len = len(str(row[idx - 1]))
                if val_len > max_len:
                    max_len = val_len
            ws.column_dimensions[get_column_letter(idx)].width = min(max_len + 4, 42)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
