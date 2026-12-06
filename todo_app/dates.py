"""日付の整形と期日の判定。日本時間（UTC+9、夏時間なし）で扱う。"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Literal

JST = timezone(timedelta(hours=9), "Asia/Tokyo")
_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_WEEKDAYS = "月火水木金土日"

DueStatus = Literal["overdue", "today", "tomorrow", "upcoming"]


def today_in_tokyo(now: datetime | None = None) -> str:
    current = now or datetime.now(JST)
    return current.astimezone(JST).strftime("%Y-%m-%d")


def _parse(value: str) -> date | None:
    match = _ISO_DATE.match(value)
    if not match:
        return None
    try:
        return date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None


def normalize_due_date(value: str) -> str:
    text = value.strip()
    if _ISO_DATE.match(text):
        return text
    if re.match(r"^\d{4}-\d{2}-\d{2}T", text):
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return text
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return today_in_tokyo(parsed)
    return text


def is_valid_date(value: str) -> bool:
    return _parse(value) is not None


def format_due_date(value: str) -> str:
    parsed = _parse(value)
    if parsed is None:
        return value
    weekday = _WEEKDAYS[parsed.weekday()]
    return f"{parsed.year}年{parsed.month}月{parsed.day}日（{weekday}）"


def add_days(iso_date: str, days: int) -> str:
    parsed = _parse(iso_date)
    if parsed is None:
        return iso_date
    return (parsed + timedelta(days=days)).isoformat()


def due_status(due_date: str, today: str) -> DueStatus:
    if due_date < today:
        return "overdue"
    if due_date == today:
        return "today"
    if due_date == add_days(today, 1):
        return "tomorrow"
    return "upcoming"
