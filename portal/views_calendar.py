from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from .filters import parse_int
from .models import (
    Attendance,
    CRRedemption,
    CRRequest,
    Holiday,
    LeaveRequest,
    NightAllowanceRequest,
    Shift,
)
from .services import NIGHT_SHIFT_CODE

User = get_user_model()


def _parse_year_month(request) -> tuple[int, int]:
    today = timezone.localdate()
    month_param = (request.GET.get("month") or "").strip()
    year_param = (request.GET.get("year") or "").strip()

    if "-" in month_param:
        parts = month_param.split("-", 1)
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            y, m = int(parts[0]), int(parts[1])
            if 1970 <= y <= 2100 and 1 <= m <= 12:
                return y, m

    if year_param.isdigit() and month_param.isdigit():
        y, m = int(year_param), int(month_param)
        if 1970 <= y <= 2100 and 1 <= m <= 12:
            return y, m

    return today.year, today.month


def _resolve_target_employee(request):
    user = request.user
    if user.is_admin_role:
        emp_id = (request.GET.get("employee") or "").strip()
        if emp_id.isdigit():
            target = User.objects.filter(pk=int(emp_id), role=User.Role.EMPLOYEE).first()
            if target is not None:
                return target, "employee"
        return None, "team"
    return user, "employee"


@login_required
def calendar_view(request):
    year, month = _parse_year_month(request)
    today = timezone.localdate()
    target_employee, mode = _resolve_target_employee(request)
    shift_id = parse_int(request.GET.get("shift"))
    selected_shift = Shift.objects.filter(pk=shift_id).first() if shift_id else None

    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])

    prev_anchor = first_day - timedelta(days=1)
    next_anchor = last_day + timedelta(days=1)

    cal = calendar.Calendar(firstweekday=6)  # Sunday - Saturday
    raw_weeks = cal.monthdatescalendar(year, month)

    # Batch-fetch all records covering the displayed month (zero N+1)
    holidays_qs = Holiday.objects.filter(
        holiday_date__gte=first_day, holiday_date__lte=last_day
    ).select_related("source_file").defer("source_file__file_data")

    att_qs = Attendance.objects.filter(
        att_date__gte=first_day, att_date__lte=last_day
    ).select_related("employee", "shift")

    na_qs = NightAllowanceRequest.objects.filter(
        night_date__gte=first_day, night_date__lte=last_day
    ).select_related("employee", "shift")

    cr_qs = CRRequest.objects.filter(
        holiday_date__gte=first_day, holiday_date__lte=last_day
    ).select_related("employee", "shift")

    red_qs = CRRedemption.objects.filter(
        from_date__lte=last_day, to_date__gte=first_day
    ).select_related("employee", "cr_request")

    leave_qs = LeaveRequest.objects.filter(
        from_date__lte=last_day, to_date__gte=first_day
    ).select_related("employee")

    if target_employee is not None:
        att_qs = att_qs.filter(employee=target_employee)
        na_qs = na_qs.filter(employee=target_employee)
        cr_qs = cr_qs.filter(employee=target_employee)
        red_qs = red_qs.filter(employee=target_employee)
        leave_qs = leave_qs.filter(employee=target_employee)

    if selected_shift is not None:
        att_qs = att_qs.filter(shift=selected_shift)
        na_qs = na_qs.filter(shift=selected_shift)
        cr_qs = cr_qs.filter(shift=selected_shift)

    holidays_by_date: dict[date, Holiday] = {h.holiday_date: h for h in holidays_qs}

    att_by_date: dict[date, list[Attendance]] = defaultdict(list)
    for att in att_qs:
        att_by_date[att.att_date].append(att)

    na_by_date: dict[date, list[NightAllowanceRequest]] = defaultdict(list)
    for na in na_qs:
        na_by_date[na.night_date].append(na)

    cr_by_date: dict[date, list[CRRequest]] = defaultdict(list)
    for cr in cr_qs:
        cr_by_date[cr.holiday_date].append(cr)

    red_by_date: dict[date, list[CRRedemption]] = defaultdict(list)
    for red in red_qs:
        cur = max(red.from_date, first_day)
        end = min(red.to_date, last_day)
        while cur <= end:
            red_by_date[cur].append(red)
            cur += timedelta(days=1)

    leave_by_date: dict[date, list[LeaveRequest]] = defaultdict(list)
    for lv in leave_qs:
        cur = max(lv.from_date, first_day)
        end = min(lv.to_date, last_day)
        while cur <= end:
            leave_by_date[cur].append(lv)
            cur += timedelta(days=1)

    # Monthly summary metrics
    total_present = 0
    total_night = 0
    total_na = 0
    total_na_pending = 0
    total_cr = 0
    total_leave_days = 0

    weeks = []
    for week in raw_weeks:
        week_cells = []
        for day_date in week:
            in_month = day_date.month == month
            holiday = holidays_by_date.get(day_date) if in_month else None
            day_atts = att_by_date.get(day_date, []) if in_month else []
            day_nas = na_by_date.get(day_date, []) if in_month else []
            day_crs = cr_by_date.get(day_date, []) if in_month else []
            day_reds = red_by_date.get(day_date, []) if in_month else []
            day_leaves = leave_by_date.get(day_date, []) if in_month else []

            cell = {
                "date": day_date,
                "iso": day_date.isoformat(),
                "day": day_date.day,
                "in_month": in_month,
                "is_today": day_date == today,
                "holiday": holiday,
            }

            if in_month:
                if mode == "employee":
                    att = day_atts[0] if day_atts else None
                    na = day_nas[0] if day_nas else None
                    cr = day_crs[0] if day_crs else None
                    red = day_reds[0] if day_reds else None
                    is_night = bool(att and att.shift.shift_code == NIGHT_SHIFT_CODE)
                    if att:
                        total_present += 1
                    if is_night:
                        total_night += 1
                    if na:
                        total_na += 1
                        if na.status == NightAllowanceRequest.Status.PENDING:
                            total_na_pending += 1
                    if cr:
                        total_cr += 1
                    if day_leaves:
                        total_leave_days += 1

                    cell.update(
                        {
                            "attendance": att,
                            "is_night": is_night,
                            "night_allowance": na,
                            "is_na_eligible": is_night and na is None,
                            "cr_request": cr,
                            "cr_redemption": red,
                            "leaves": day_leaves,
                        }
                    )
                else:
                    s_counts = {"S1": 0, "S2": 0, "S3": 0, "S4": 0}
                    for att in day_atts:
                        if att.shift.shift_code in s_counts:
                            s_counts[att.shift.shift_code] += 1
                    present_count = len(day_atts)
                    night_count = s_counts["S3"]
                    na_pending = sum(
                        1 for n in day_nas if n.status == NightAllowanceRequest.Status.PENDING
                    )
                    active_leaves = [
                        lv
                        for lv in day_leaves
                        if lv.status in (LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED)
                    ]

                    total_present += present_count
                    total_night += night_count
                    total_na += len(day_nas)
                    total_na_pending += na_pending
                    total_cr += len(day_crs)
                    total_leave_days += len(active_leaves)

                    cell.update(
                        {
                            "present_count": present_count,
                            "night_count": night_count,
                            "shift_breakdown": (
                                f"S1:{s_counts['S1']} S2:{s_counts['S2']} "
                                f"S3:{s_counts['S3']} S4:{s_counts['S4']}"
                            ),
                            "leave_count": len(active_leaves),
                            "cr_count": len(day_crs) + len(day_reds),
                            "na_count": len(day_nas),
                            "na_pending_count": na_pending,
                        }
                    )

            week_cells.append(cell)
        weeks.append(week_cells)

    default_selected_date = (
        today.isoformat() if (today.year == year and today.month == month) else first_day.isoformat()
    )

    employees = (
        User.objects.filter(role=User.Role.EMPLOYEE).order_by("username")
        if request.user.is_admin_role
        else User.objects.none()
    )

    context = {
        "mode": mode,
        "target_employee": target_employee,
        "employees": employees,
        "shifts": Shift.objects.all(),
        "selected_shift": selected_shift,
        "year": year,
        "month": month,
        "month_name": first_day.strftime("%B %Y"),
        "selected_month_value": f"{year:04d}-{month:02d}",
        "prev_month_value": f"{prev_anchor.year:04d}-{prev_anchor.month:02d}",
        "next_month_value": f"{next_anchor.year:04d}-{next_anchor.month:02d}",
        "today_month_value": f"{today.year:04d}-{today.month:02d}",
        "default_selected_date": default_selected_date,
        "weeks": weeks,
        "weekday_headers": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "summary": {
            "present": total_present,
            "night": total_night,
            "holidays": len(holidays_by_date),
            "leaves": total_leave_days,
            "crs": total_cr,
            "night_allowances": total_na,
            "night_allowances_pending": total_na_pending,
        },
    }
    return render(request, "portal/calendar.html", context)


@login_required
def calendar_day_details(request):
    raw_date = (request.GET.get("date") or "").strip()
    try:
        target_date = date.fromisoformat(raw_date)
    except ValueError:
        return JsonResponse({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)

    target_employee, mode = _resolve_target_employee(request)
    shift_id = parse_int(request.GET.get("shift"))
    selected_shift = Shift.objects.filter(pk=shift_id).first() if shift_id else None

    holidays = list(
        Holiday.objects.filter(holiday_date=target_date)
        .select_related("source_file")
        .defer("source_file__file_data")
    )
    att_qs = (
        Attendance.objects.filter(att_date=target_date)
        .select_related("employee", "shift")
        .order_by("shift__shift_code", "employee__username")
    )
    na_qs = (
        NightAllowanceRequest.objects.filter(night_date=target_date)
        .select_related("employee", "shift")
        .order_by("employee__username")
    )
    cr_qs = (
        CRRequest.objects.filter(holiday_date=target_date)
        .select_related("employee", "shift")
        .order_by("employee__username")
    )
    red_qs = (
        CRRedemption.objects.filter(from_date__lte=target_date, to_date__gte=target_date)
        .select_related("employee", "cr_request")
        .order_by("employee__username")
    )
    leave_qs = (
        LeaveRequest.objects.filter(from_date__lte=target_date, to_date__gte=target_date)
        .select_related("employee")
        .order_by("employee__username")
    )

    if target_employee is not None:
        att_qs = att_qs.filter(employee=target_employee)
        na_qs = na_qs.filter(employee=target_employee)
        cr_qs = cr_qs.filter(employee=target_employee)
        red_qs = red_qs.filter(employee=target_employee)
        leave_qs = leave_qs.filter(employee=target_employee)

    if selected_shift is not None:
        att_qs = att_qs.filter(shift=selected_shift)
        na_qs = na_qs.filter(shift=selected_shift)
        cr_qs = cr_qs.filter(shift=selected_shift)

    attendances_data = []
    shift_counts = {"S1": 0, "S2": 0, "S3": 0, "S4": 0}
    for att in att_qs:
        if att.shift.shift_code in shift_counts:
            shift_counts[att.shift.shift_code] += 1
        attendances_data.append(
            {
                "employee": att.employee.username,
                "shift_code": att.shift.shift_code,
                "shift_name": att.shift.shift_name,
                "in_time": att.in_time.strftime("%H:%M"),
                "out_time": att.out_time.strftime("%H:%M"),
                "status": att.status,
                "is_night": att.shift.shift_code == NIGHT_SHIFT_CODE,
            }
        )

    payload = {
        "date": target_date.isoformat(),
        "date_display": target_date.strftime("%A, %d %B %Y"),
        "mode": mode,
        "employee_name": target_employee.username if target_employee else "All Employees",
        "holidays": [
            {"name": h.holiday_name, "source_file": h.source_file.file_name} for h in holidays
        ],
        "attendances": attendances_data,
        "night_allowances": [
            {
                "employee": na.employee.username,
                "shift_code": na.shift.shift_code,
                "night_month": na.night_month,
                "status": na.status,
                "admin_remark": na.admin_remark,
            }
            for na in na_qs
        ],
        "cr_requests": [
            {
                "employee": cr.employee.username,
                "shift_code": cr.shift.shift_code,
                "status": cr.status,
                "credited_month": cr.credited_month,
                "admin_remark": cr.admin_remark,
            }
            for cr in cr_qs
        ],
        "cr_redemptions": [
            {
                "employee": red.employee.username,
                "redeem_month": red.redeem_month,
                "status": red.status,
                "admin_remark": red.admin_remark,
            }
            for red in red_qs
        ],
        "leaves": [
            {
                "employee": lv.employee.username,
                "leave_type": lv.get_leave_type_display(),
                "from_date": lv.from_date.isoformat(),
                "to_date": lv.to_date.isoformat(),
                "total_days": lv.total_days,
                "status": lv.status,
                "admin_remark": lv.admin_remark,
            }
            for lv in leave_qs
        ],
        "summary": {
            "present_count": len(attendances_data),
            "s1_count": shift_counts["S1"],
            "s2_count": shift_counts["S2"],
            "s3_count": shift_counts["S3"],
            "s4_count": shift_counts["S4"],
            "leave_count": leave_qs.count(),
            "cr_count": cr_qs.count() + red_qs.count(),
            "night_allowance_count": na_qs.count(),
        },
    }
    return JsonResponse(payload)
