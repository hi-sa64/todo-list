from dataclasses import replace
from datetime import UTC, datetime

from todo_app.calendar import (
    CalendarItem,
    build_ics,
    build_month,
    google_event_url,
    shift_month,
)
from todo_app.times import TimeRange


def item(due_date: str, title: str = "レストラン") -> CalendarItem:
    return CalendarItem(
        id="123e4567-e89b-12d3-a456-426614174000",
        title=title,
        content="予約",
        due_date=due_date,
        status="upcoming",
        google_url="https://calendar.google.com/calendar/render?action=TEMPLATE",
    )


def test_month_places_item_on_its_due_date() -> None:
    weeks = build_month(
        2026, 12, [item("2026-12-09"), item("2026-12-10", "接続確認")], "2026-12-08"
    )
    placed = {cell.iso: [entry.title for entry in cell.items] for week in weeks for cell in week}
    assert placed["2026-12-09"] == ["レストラン"]
    assert placed["2026-12-10"] == ["接続確認"]
    assert placed["2026-12-08"] == []
    assert weeks[0][0].iso == "2026-11-29"
    assert weeks[0][0].in_month is False


def test_shift_month_crosses_year() -> None:
    assert shift_month(2026, 1, -1) == "2025-12"
    assert shift_month(2026, 12, 1) == "2027-01"


def test_ics_uses_due_date_and_keeps_a_stable_id() -> None:
    class Todo:
        id = "123e4567-e89b-12d3-a456-426614174000"
        title = "会議, 参加"
        content = "1行目\n2行目"
        due_date = "2026-12-09"
        start_time = ""
        end_time = ""
        updated_at = "2026-12-04T19:27:27.991Z"

    body = build_ics([Todo()], now=datetime(2026, 12, 8, 0, 0, tzinfo=UTC))
    assert "BEGIN:VCALENDAR" in body
    assert "UID:123e4567-e89b-12d3-a456-426614174000@todo-list" in body
    assert "DTSTART;VALUE=DATE:20261209" in body
    assert "DTEND;VALUE=DATE:20261210" in body
    assert "SUMMARY:会議\\, 参加" in body
    assert "DESCRIPTION:1行目\\n2行目" in body
    assert body.endswith("\r\n")


def test_google_event_is_all_day() -> None:
    url = google_event_url("レストラン", "予約", "2026-12-09")
    assert url is not None
    assert "dates=20261209%2F20261210" in url
    assert "ctz=Asia%2FTokyo" in url
    assert google_event_url("x", "", "not-a-date") is None


def test_google_event_has_time_when_given() -> None:
    url = google_event_url("レストラン", "予約", "2026-12-09", TimeRange("19:00", "21:30"))
    assert url is not None
    assert "dates=20261209T190000%2F20261209T213000" in url
    assert "ctz=Asia%2FTokyo" in url


def test_google_event_without_end_lasts_an_hour_and_can_cross_midnight() -> None:
    url = google_event_url("夜", "", "2026-12-09", TimeRange("23:30"))
    assert url is not None
    assert "dates=20261209T233000%2F20261210T003000" in url
    url = google_event_url("夜勤", "", "2026-12-09", TimeRange("22:00", "06:00"))
    assert url is not None
    assert "dates=20261209T220000%2F20261210T060000" in url


def make_todo(start_time: str = "", end_time: str = "", content: str = "") -> object:
    class Todo:
        id = "123e4567-e89b-12d3-a456-426614174000"
        title = "レストラン"
        due_date = "2026-12-09"
        updated_at = ""

    todo = Todo()
    todo.start_time = start_time  # type: ignore[attr-defined]
    todo.end_time = end_time  # type: ignore[attr-defined]
    todo.content = content  # type: ignore[attr-defined]
    return todo


def test_ics_uses_time_field_in_utc() -> None:
    body = build_ics([make_todo("19:00", "21:00")], now=datetime(2026, 12, 8, tzinfo=UTC))  # type: ignore[list-item]
    assert "DTSTART:20261209T100000Z" in body
    assert "DTEND:20261209T120000Z" in body
    assert "VALUE=DATE" not in body


def test_ics_reads_time_from_content_when_field_is_empty() -> None:
    body = build_ics([make_todo(content="19：00～予定")], now=datetime(2026, 12, 8, tzinfo=UTC))  # type: ignore[list-item]
    assert "DTSTART:20261209T100000Z" in body
    assert "DTEND:20261209T110000Z" in body


def test_month_lists_all_day_first_then_by_time() -> None:
    entries = [
        replace(item("2026-12-09", "夜"), time_label="19:00〜"),
        replace(item("2026-12-09", "朝"), time_label="09:00〜"),
        item("2026-12-09", "終日"),
    ]
    weeks = build_month(2026, 12, entries, "2026-12-08")
    placed = {cell.iso: [entry.title for entry in cell.items] for week in weeks for cell in week}
    assert placed["2026-12-09"] == ["終日", "朝", "夜"]
