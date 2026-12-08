from collections.abc import Iterator
from typing import Any

import pytest
from flask.testing import FlaskClient

import app as app_module
from todo_app import todos

TODO_ID = "123e4567-e89b-12d3-a456-426614174000"
ORIGIN = {"Origin": "http://localhost"}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[FlaskClient]:
    monkeypatch.setenv("APPS_SCRIPT_URL", "https://script.google.com/macros/s/x/exec")
    monkeypatch.setenv("APPS_SCRIPT_SECRET", "test")
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client


def fake_call(responses: dict[str, dict[str, Any]], calls: list[dict[str, Any]]):
    def _call(body: dict[str, Any]) -> dict[str, Any]:
        calls.append(body)
        return responses[body["action"]]

    return _call


def test_index_lists_todos(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    todo = {"id": TODO_ID, "title": "レポート", "content": "", "dueDate": "2099-01-01"}
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": [todo]}}, calls))
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "レポート" in page
    assert "2099年1月1日" in page


def test_index_filters_by_keyword(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    listed = [
        {
            "id": TODO_ID,
            "title": "会議に参加",
            "content": "次回のイベント打合せ",
            "dueDate": "2099-01-02",
        },
        {
            "id": "123e4567-e89b-12d3-a456-426614174001",
            "title": "レポート提出",
            "content": "第3章を書く",
            "dueDate": "2099-01-03",
        },
        {
            "id": "123e4567-e89b-12d3-a456-426614174002",
            "title": "期限を過ぎた課題",
            "content": "昨日まで",
            "dueDate": "2000-01-01",
        },
    ]
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": listed}}, []))

    title_hit = client.get("/?q=会議").get_data(as_text=True)
    assert "会議に参加" in title_hit
    assert "レポート提出" not in title_hit
    assert "「会議」の検索結果 1件" in title_hit

    content_hit = client.get("/?q=打合せ").get_data(as_text=True)
    assert "会議に参加" in content_hit
    assert "レポート提出" not in content_hit

    status_hit = client.get("/?q=予定").get_data(as_text=True)
    assert "会議に参加" in status_hit
    assert "レポート提出" in status_hit
    assert "期限を過ぎた課題" not in status_hit

    missed = client.get("/?q=存在しない言葉").get_data(as_text=True)
    assert "見つかりませんでした" in missed
    assert "会議に参加" not in missed


def test_index_finds_due_date_by_month_and_day(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = [
        {"id": TODO_ID, "title": "レストラン", "content": "予約", "dueDate": "2099-12-09"},
        {
            "id": "123e4567-e89b-12d3-a456-426614174001",
            "title": "接続確認",
            "content": "",
            "dueDate": "2099-12-10",
        },
        {
            "id": "123e4567-e89b-12d3-a456-426614174002",
            "title": "来年の同じ日",
            "content": "",
            "dueDate": "2100-12-09",
        },
    ]
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": listed}}, []))

    for query in ("12月9日", "12月09日", "12/9", "12/09", "１２月９日", "12月9"):
        page = client.get("/", query_string={"q": query}).get_data(as_text=True)
        assert "レストラン" in page, query
        assert "来年の同じ日" in page, query
        assert "接続確認" not in page, query

    exact_year = client.get("/", query_string={"q": "2099年12月9日"}).get_data(as_text=True)
    assert "レストラン" in exact_year
    assert "来年の同じ日" not in exact_year

    with_title = client.get("/", query_string={"q": "予約 12月09日"}).get_data(as_text=True)
    assert "レストラン" in with_title
    assert "来年の同じ日" not in with_title


def test_index_ignores_blank_keyword(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    listed = [
        {"id": TODO_ID, "title": "会議に参加", "content": "", "dueDate": "2099-01-02"},
        {
            "id": "123e4567-e89b-12d3-a456-426614174001",
            "title": "レポート提出",
            "content": "",
            "dueDate": "2099-01-03",
        },
    ]
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": listed}}, []))
    page = client.get("/?q=%20%20").get_data(as_text=True)
    assert "会議に参加" in page
    assert "レポート提出" in page
    assert "検索結果" not in page


def test_calendar_page_and_feed(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    listed = [
        {"id": TODO_ID, "title": "レストラン", "content": "予約", "dueDate": "2026-12-09"},
        {
            "id": "123e4567-e89b-12d3-a456-426614174001",
            "title": "接続確認",
            "content": "",
            "dueDate": "2026-12-10",
        },
    ]
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": listed}}, []))

    page = client.get("/calendar", query_string={"month": "2026-12", "day": "2026-12-09"})
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "レストラン" in html
    assert "2026年12月9日" in html
    assert html.count("接続確認") == 1
    assert "Googleカレンダーに登録" in html

    feed = client.get("/calendar.ics")
    assert feed.status_code == 200
    assert feed.mimetype == "text/calendar"
    assert "DTSTART;VALUE=DATE:20261209" in feed.get_data(as_text=True)


def test_index_not_configured(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APPS_SCRIPT_URL")
    response = client.get("/")
    assert "まだ設定されていません" in response.get_data(as_text=True)


def test_create_validates(client: FlaskClient) -> None:
    response = client.post("/new", data={"title": "", "dueDate": "2099-01-01"}, headers=ORIGIN)
    assert "タイトルを入力してください" in response.get_data(as_text=True)


def test_create_redirects(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = {"id": TODO_ID, "title": "a", "dueDate": "2099-01-01"}
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(todos, "_call", fake_call({"create": {"ok": True, "todo": created}}, calls))
    response = client.post(
        "/new", data={"title": "a", "content": "", "dueDate": "2099-01-01"}, headers=ORIGIN
    )
    assert response.status_code == 302
    assert calls[0]["todo"]["dueDate"] == "2099-01-01"


def test_create_sends_times(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = {"id": TODO_ID, "title": "a", "dueDate": "2099-01-01"}
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(todos, "_call", fake_call({"create": {"ok": True, "todo": created}}, calls))
    response = client.post(
        "/new",
        data={"title": "a", "dueDate": "2099-01-01", "startTime": "9:00", "endTime": "10:30"},
        headers=ORIGIN,
    )
    assert response.status_code == 302
    assert calls[0]["todo"]["startTime"] == "09:00"
    assert calls[0]["todo"]["endTime"] == "10:30"


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        ("", "10:00", "開始時刻も入力してください"),
        ("10:00", "09:00", "開始時刻より後にしてください"),
        ("25:00", "", "のように入力してください"),
    ],
)
def test_create_validates_times(client: FlaskClient, start: str, end: str, message: str) -> None:
    response = client.post(
        "/new",
        data={"title": "a", "dueDate": "2099-01-01", "startTime": start, "endTime": end},
        headers=ORIGIN,
    )
    assert message in response.get_data(as_text=True)


def test_calendar_shows_time_and_links_timed_event(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = [
        {
            "id": TODO_ID,
            "title": "レストラン",
            "content": "",
            "dueDate": "2099-12-09",
            "startTime": "19:00",
            "endTime": "21:00",
        },
    ]
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(todos, "_call", fake_call({"list": {"ok": True, "todos": listed}}, calls))
    page = client.get("/calendar?month=2099-12").get_data(as_text=True)
    assert "19:00〜21:00" in page
    assert "20991209T190000%2F20991209T210000" in page
    ics = client.get("/calendar.ics").get_data(as_text=True)
    assert "DTSTART:20991209T100000Z" in ics


def test_post_without_origin_is_rejected(client: FlaskClient) -> None:
    response = client.post("/new", data={"title": "a", "dueDate": "2099-01-01"})
    assert response.status_code == 403


def test_edit_rejects_bad_id(client: FlaskClient) -> None:
    assert client.get("/todos/nope/edit").status_code == 404


def test_delete_redirects(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(todos, "_call", fake_call({"delete": {"ok": True}}, calls))
    response = client.post(f"/todos/{TODO_ID}/delete", headers=ORIGIN)
    assert response.status_code == 302
    assert calls == [{"action": "delete", "id": TODO_ID}]


def test_config_strips_bom(monkeypatch: pytest.MonkeyPatch) -> None:
    bom = "\N{ZERO WIDTH NO-BREAK SPACE}"
    monkeypatch.setenv("APPS_SCRIPT_URL", f"{bom}https://script.google.com/macros/s/x/exec\n")
    monkeypatch.setenv("APPS_SCRIPT_SECRET", f"{bom}s3cret")
    assert todos._config() == ("https://script.google.com/macros/s/x/exec", "s3cret")
