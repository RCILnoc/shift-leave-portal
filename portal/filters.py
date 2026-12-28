from __future__ import annotations

import calendar
import re
from datetime import date

from django.core.paginator import Paginator

_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def parse_iso_date(raw: str | None) -> date | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_month_str(raw: str | None) -> str:
    text = (raw or "").strip()
    if _MONTH_RE.match(text):
        return text
    return ""


def month_date_bounds(month_str: str) -> tuple[date, date] | None:
    valid = parse_month_str(month_str)
    if not valid:
        return None
    year_s, month_s = valid.split("-")
    year, month = int(year_s), int(month_s)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def parse_int(raw: str | None) -> int | None:
    text = (raw or "").strip()
    if text.isdigit():
        return int(text)
    return None


def paginate_queryset(request, queryset, param_name: str = "page", per_page: int = 50):
    paginator = Paginator(queryset, per_page)
    page_obj = paginator.get_page(request.GET.get(param_name))
    params = request.GET.copy()
    params.pop(param_name, None)
    return page_obj, params.urlencode()
