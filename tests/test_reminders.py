import io
import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from flask.testing import FlaskClient

import app as app_module
from todo_app import line, reminders, todos

# 日本時間 2026-12-07 09:00 → 「明日」は 2026-12-08
NOW = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)


def make_todo(title: str, due_date: str) -> todos.Todo:
    return todos.Todo(
        id=title, title=title, content="", due_date=due_date, created_at="", updated_at=""
    )


@pytest.fixture
def line_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LINE_CHANNEL_ACCESS_TOKEN", "token")
    monkeypatch.setenv("LINE_USER_ID", "U123")


@pytest.fixture
def todo_list(monkeypatch: pytest.MonkeyPatch) -> None:
    items = [
        make_todo("今日の用事", "2026-12-07"),
        make_todo("レポート提出", "2026-12-08"),
        make_todo("資料の準備", "2026-12-08"),
        make_todo("来週の用事", "2026-12-15"),
    ]
    monkeypatch.setattr(todos, "list_todos", lambda: todos.TodoList(items, None))


def capture_push(
    monkeypatch: pytest.MonkeyPatch, sent: bool = True
) -> list[tuple[line.LineConfig, str, str]]:
    calls: list[tuple[line.LineConfig, str, str]] = []

    def fake_push(config: line.LineConfig, text: str, retry_key: str) -> bool:
        calls.append((config, text, retry_key))
        return sent

    monkeypatch.setattr(line, "push_text", fake_push)
    return calls


def test_build_message() -> None:
    text = reminders.build_message([make_todo("レポート提出", "2026-12-08")], "2026-12-08")
    assert text == "【明日の予定】2026年12月8日（火）\n\n・レポート提出\n\n全1件"


def test_build_message_shows_times_in_order() -> None:
    due = [
        todos.Todo(
            id="b",
            title="夕食",
            content="19:00～",
            due_date="2026-12-08",
            created_at="",
            updated_at="",
        ),
        todos.Todo(
            id="a",
            title="会議",
            content="",
            due_date="2026-12-08",
            created_at="",
            updated_at="",
            start_time="09:00",
            end_time="10:00",
        ),
    ]
    text = reminders.build_message(due, "2026-12-08")
    assert "・09:00〜10:00 会議\n・19:00〜 夕食" in text


def test_sends_only_todos_due_tomorrow(
    monkeypatch: pytest.MonkeyPatch, line_env: None, todo_list: None
) -> None:
    calls = capture_push(monkeypatch)
    result = reminders.send_tomorrow_reminder(NOW)
    assert result == reminders.ReminderResult("sent", "2026-12-08", 2)
    config, text, retry_key = calls[0]
    assert config.user_id == "U123"
    assert "レポート提出" in text and "資料の準備" in text
    assert "今日の用事" not in text and "来週の用事" not in text
    assert retry_key == reminders.retry_key_for("2026-12-08")


def test_retry_key_is_stable_per_day() -> None:
    assert reminders.retry_key_for("2026-12-08") == reminders.retry_key_for("2026-12-08")
    assert reminders.retry_key_for("2026-12-08") != reminders.retry_key_for("2026-12-09")


def test_nothing_due_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, line_env: None, todo_list: None
) -> None:
    calls = capture_push(monkeypatch)
    later = datetime(2026, 12, 20, 0, 0, tzinfo=UTC)
    assert reminders.send_tomorrow_reminder(later).status == "nothing_due"
    assert calls == []


def test_line_not_configured(monkeypatch: pytest.MonkeyPatch, todo_list: None) -> None:
    monkeypatch.delenv("LINE_CHANNEL_ACCESS_TOKEN", raising=False)
    calls = capture_push(monkeypatch)
    assert reminders.send_tomorrow_reminder(NOW).status == "line_not_configured"
    assert calls == []


def test_duplicate_run_reports_already_sent(
    monkeypatch: pytest.MonkeyPatch, line_env: None, todo_list: None
) -> None:
    capture_push(monkeypatch, sent=False)
    assert reminders.send_tomorrow_reminder(NOW).status == "already_sent"


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def test_push_text_request(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(request: urllib.request.Request, timeout: int) -> FakeResponse:
        captured["request"] = request
        return FakeResponse(b"{}")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    config = line.LineConfig(channel_access_token="token", user_id="U123")
    assert line.push_text(config, "hello", "key-1") is True
    request = captured["request"]
    assert request.full_url == line.PUSH_URL
    assert request.get_header("Authorization") == "Bearer token"
    assert request.get_header("X-line-retry-key") == "key-1"
    assert json.loads(request.data) == {
        "to": "U123",
        "messages": [{"type": "text", "text": "hello"}],
    }


@pytest.mark.parametrize(("status", "expected"), [(409, False), (400, None), (500, None)])
def test_push_text_errors(
    monkeypatch: pytest.MonkeyPatch, status: int, expected: bool | None
) -> None:
    def fake_urlopen(request: urllib.request.Request, timeout: int) -> FakeResponse:
        raise urllib.error.HTTPError(line.PUSH_URL, status, "error", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    config = line.LineConfig(channel_access_token="token", user_id="U123")
    if expected is None:
        with pytest.raises(line.LineError):
            line.push_text(config, "hello", "key-1")
    else:
        assert line.push_text(config, "hello", "key-1") is expected


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[FlaskClient]:
    monkeypatch.setenv("CRON_SECRET", "cron-secret-for-tests")
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client


def test_endpoint_requires_secret(client: FlaskClient) -> None:
    assert client.get("/api/cron/line-reminder").status_code == 401
    wrong = {"Authorization": "Bearer wrong"}
    assert client.get("/api/cron/line-reminder", headers=wrong).status_code == 401


def test_endpoint_refuses_when_secret_unset(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CRON_SECRET")
    assert client.get("/api/cron/line-reminder").status_code == 503


def test_endpoint_sends(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    result = reminders.ReminderResult("sent", "2026-12-08", 2)
    monkeypatch.setattr(reminders, "send_tomorrow_reminder", lambda: result)
    response = client.get(
        "/api/cron/line-reminder", headers={"Authorization": "Bearer cron-secret-for-tests"}
    )
    assert response.status_code == 200
    assert response.get_json() == {"ok": True, "status": "sent", "date": "2026-12-08", "count": 2}


def test_endpoint_reports_line_failure(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> reminders.ReminderResult:
        raise line.LineError("line_push_failed")

    monkeypatch.setattr(reminders, "send_tomorrow_reminder", fail)
    response = client.get(
        "/api/cron/line-reminder", headers={"Authorization": "Bearer cron-secret-for-tests"}
    )
    assert response.status_code == 502
    assert response.get_json()["error"] == "line_push_failed"
