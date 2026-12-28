from __future__ import annotations

import calendar
import re
from datetime import date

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
