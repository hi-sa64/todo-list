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
