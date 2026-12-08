import pytest

from todo_app.times import TimeRange, event_time, find_time_range, normalize_time


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("19：00～予定", TimeRange("19:00")),
        ("19:00-21:30 飲み会", TimeRange("19:00", "21:30")),
        ("19時半から", TimeRange("19:30")),
        ("10時30分〜12時", TimeRange("10:30", "12:00")),
        ("午後7時～9時", TimeRange("19:00", "21:00")),
        ("PM7:00 集合", TimeRange("19:00")),
        ("予約 18時", TimeRange("18:00")),
    ],
)
def test_finds_time_written_in_text(text: str, expected: TimeRange) -> None:
    assert find_time_range(text) == expected


@pytest.mark.parametrize("text", ["3時間勉強する", "12/9 に提出", "1:2の比率", "25:00", "レポート"])
def test_ignores_text_that_is_not_a_time(text: str) -> None:
    assert find_time_range(text) is None


def test_normalize_time() -> None:
    assert normalize_time("9:05") == "09:05"
    assert normalize_time("09:05:00") == "09:05"
    assert normalize_time("24:00") == ""
    assert normalize_time("") == ""


def test_time_field_wins_over_text() -> None:
    assert event_time("09:00", "10:30", "19:00 会議") == TimeRange("09:00", "10:30")
    assert event_time("", "", "会議", "14:00～") == TimeRange("14:00")
    assert event_time("", "", "会議", "メモ") is None
    assert TimeRange("19:00", "21:00").label == "19:00〜21:00"
    assert TimeRange("19:00").label == "19:00〜"
