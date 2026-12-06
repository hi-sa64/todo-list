from datetime import UTC, datetime

from todo_app.dates import (
    add_days,
    due_status,
    format_due_date,
    is_valid_date,
    normalize_due_date,
    today_in_tokyo,
)


def test_today_in_tokyo_crosses_midnight() -> None:
    assert today_in_tokyo(datetime(2026, 12, 5, 15, 30, tzinfo=UTC)) == "2026-12-06"


def test_normalize_due_date() -> None:
    assert normalize_due_date(" 2026-12-06 ") == "2026-12-06"
    assert normalize_due_date("2026-12-05T15:00:00.000Z") == "2026-12-06"
    assert normalize_due_date("abc") == "abc"


def test_format_due_date() -> None:
    assert format_due_date("2026-12-06") == "2026年12月6日（日）"
    assert format_due_date("not a date") == "not a date"


def test_add_days_month_end() -> None:
    assert add_days("2026-12-31", 1) == "2027-01-01"


def test_is_valid_date() -> None:
    assert is_valid_date("2026-02-28")
    assert not is_valid_date("2026-02-30")
    assert not is_valid_date("")


def test_due_status() -> None:
    today = "2026-12-06"
    assert due_status("2026-12-05", today) == "overdue"
    assert due_status("2026-12-06", today) == "today"
    assert due_status("2026-12-07", today) == "tomorrow"
    assert due_status("2026-12-20", today) == "upcoming"
