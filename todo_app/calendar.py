"""予定を月間カレンダーと iCalendar（.ics）にする。"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol
from urllib.parse import quote, urlencode

from todo_app.dates import JST
from todo_app.times import TimeRange, event_time, to_minutes

_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
WEEKDAY_LABELS = ("日", "月", "火", "水", "木", "金", "土")
DEFAULT_DURATION = timedelta(hours=1)  # 終了時刻が無い予定の長さ


class DatedTodo(Protocol):
    """読むだけなので、frozen な dataclass（todos.Todo）も受け付けるようにプロパティで書く。"""

    @property
    def id(self) -> str: ...
    @property
    def title(self) -> str: ...
    @property
    def content(self) -> str: ...
    @property
    def due_date(self) -> str: ...
    @property
    def start_time(self) -> str: ...
    @property
    def end_time(self) -> str: ...
    @property
    def updated_at(self) -> str: ...


@dataclass(frozen=True)
class CalendarItem:
    id: str
    title: str
    content: str
    due_date: str
    status: str
    google_url: str
    time_label: str = ""  # 空なら終日

    @property
    def sort_key(self) -> tuple[str, str, str]:
        # 同じ日では終日を先に、時間指定は早い順
        return (self.due_date, self.time_label, self.title)


@dataclass(frozen=True)
class CalendarCell:
    iso: str
    day: int
    in_month: bool
    is_today: bool
    items: tuple[CalendarItem, ...]


def parse_month(value: str) -> tuple[int, int] | None:
    match = re.fullmatch(r"(\d{4})-(\d{2})", value)
    if match is None:
        return None
    year, month = int(match[1]), int(match[2])
    if not 1 <= month <= 12:
        return None
    return year, month


def shift_month(year: int, month: int, delta: int) -> str:
    index = year * 12 + (month - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def todo_time(todo: DatedTodo) -> TimeRange | None:
    """時刻欄、なければタイトル・内容に書かれた時刻。無ければ None（終日）。"""
    return event_time(todo.start_time, todo.end_time, todo.title, todo.content)


def event_span(day: date, when: TimeRange) -> tuple[datetime, datetime]:
    """日本時間の開始・終了。終了が開始より前なら翌日（23:00～1:00 など）。"""
    start = datetime.combine(day, time.fromisoformat(when.start), JST)
    if not when.end:
        return start, start + DEFAULT_DURATION
    end = datetime.combine(day, time.fromisoformat(when.end), JST)
    if to_minutes(when.end) <= to_minutes(when.start):
        end += timedelta(days=1)
    return start, end


def google_event_url(
    title: str, content: str, due_date: str, when: TimeRange | None = None
) -> str | None:
    """Google カレンダーの作成画面を開く URL。時刻が無ければ終日の予定にする。"""
    parsed = _as_date(due_date)
    if parsed is None:
        return None
    if when is None:
        dates = f"{parsed:%Y%m%d}/{parsed + timedelta(days=1):%Y%m%d}"
    else:
        start, end = event_span(parsed, when)
        dates = f"{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}"  # ctz の時刻として扱われる
    query = urlencode(
        {
            "action": "TEMPLATE",
            "text": title,
            "dates": dates,
            "details": content,
            "ctz": "Asia/Tokyo",
        }
    )
    return f"https://calendar.google.com/calendar/render?{query}"


def google_subscribe_url(ics_url: str) -> str:
    return "https://calendar.google.com/calendar/r?cid=" + quote(ics_url, safe="")


def webcal_url(ics_url: str) -> str:
    without_scheme = ics_url.removeprefix("https://").removeprefix("http://")
    return f"webcal://{without_scheme}"


def build_month(
    year: int,
    month: int,
    items: list[CalendarItem],
    today: str,
) -> list[list[CalendarCell]]:
    """日曜始まりの週。前後の月のマスは日付だけを薄く出す。"""
    by_date: dict[str, list[CalendarItem]] = {}
    for item in sorted(items, key=lambda entry: entry.sort_key):
        by_date.setdefault(item.due_date, []).append(item)

    first = date(year, month, 1)
    cursor = first - timedelta(days=(first.weekday() + 1) % 7)
    weeks: list[list[CalendarCell]] = []
    while len(weeks) < 6:
        week: list[CalendarCell] = []
        for _ in range(7):
            iso = cursor.isoformat()
            in_month = cursor.month == month and cursor.year == year
            week.append(
                CalendarCell(
                    iso=iso,
                    day=cursor.day,
                    in_month=in_month,
                    is_today=iso == today,
                    items=tuple(by_date.get(iso, ())) if in_month else (),
                )
            )
            cursor += timedelta(days=1)
        weeks.append(week)
        if cursor.month != month:
            break
    return weeks


def build_ics(items: Sequence[DatedTodo], now: datetime | None = None) -> str:
    """購読用の iCalendar。同じ id の予定は更新されても同じ予定として扱われる。"""
    stamp = _utc_stamp(now)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//todo-list//JA",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:やること",
        "X-WR-TIMEZONE:Asia/Tokyo",
    ]
    for item in items:
        parsed = _as_date(item.due_date)
        if parsed is None:
            continue
        when = todo_time(item)
        if when is None:
            span = [
                f"DTSTART;VALUE=DATE:{parsed:%Y%m%d}",
                f"DTEND;VALUE=DATE:{parsed + timedelta(days=1):%Y%m%d}",
                "TRANSP:TRANSPARENT",
            ]
        else:
            start, end = event_span(parsed, when)
            span = [
                f"DTSTART:{_utc_stamp(start)}",
                f"DTEND:{_utc_stamp(end)}",
                "TRANSP:OPAQUE",
            ]
        updated = _utc_stamp_from(item.updated_at) or stamp
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{item.id}@todo-list",
                f"DTSTAMP:{stamp}",
                f"LAST-MODIFIED:{updated}",
                *span[:2],
                _fold(f"SUMMARY:{_escape(item.title)}"),
                _fold(f"DESCRIPTION:{_escape(item.content)}"),
                span[2],
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _as_date(value: str) -> date | None:
    match = _ISO_DATE.fullmatch(value)
    if match is None:
        return None
    try:
        return date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    parts: list[str] = []
    while len(raw) > 73:
        cut = 73
        while cut > 0 and raw[cut] & 0xC0 == 0x80:
            cut -= 1
        parts.append(raw[:cut].decode("utf-8"))
        raw = b" " + raw[cut:]
    parts.append(raw.decode("utf-8"))
    return "\r\n".join(parts)


def _utc_stamp(now: datetime | None) -> str:
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return current.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _utc_stamp_from(value: str) -> str | None:
    text = value.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
