"""Google Apps Script（スプレッドシート）とのやりとり。"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from todo_app.dates import normalize_due_date
from todo_app.env import env
from todo_app.times import normalize_time

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20


class TodoError(Exception):
    """Apps Script 呼び出しの失敗。`code` は画面のメッセージ切り替えに使う。"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Todo:
    id: str
    title: str
    content: str
    due_date: str
    created_at: str
    updated_at: str
    start_time: str = ""  # "HH:MM"。空なら時刻なし
    end_time: str = ""


@dataclass(frozen=True)
class TodoInput:
    title: str
    content: str
    due_date: str
    start_time: str = ""
    end_time: str = ""

    def as_payload(self) -> dict[str, str]:
        return {
            "title": self.title,
            "content": self.content,
            "dueDate": self.due_date,
            "startTime": self.start_time,
            "endTime": self.end_time,
        }


@dataclass(frozen=True)
class TodoList:
    todos: list[Todo]
    spreadsheet_url: str | None


@dataclass(frozen=True)
class TodoDetail:
    todo: Todo | None
    spreadsheet_url: str | None


def _config() -> tuple[str, str] | None:
    url = env("APPS_SCRIPT_URL")
    secret = env("APPS_SCRIPT_SECRET")
    if not url or not secret:
        return None
    return url, secret


def is_configured() -> bool:
    return _config() is not None


def _as_sheet_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != "docs.google.com":
        return None
    return value


def _str(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    return value if isinstance(value, str) else ""


def _as_todo(value: object) -> Todo | None:
    if not isinstance(value, dict):
        return None
    row: dict[str, Any] = value  # type: ignore[assignment]
    if not isinstance(row.get("id"), str) or not isinstance(row.get("title"), str):
        return None
    return Todo(
        id=row["id"],
        title=row["title"],
        content=_str(row, "content"),
        due_date=normalize_due_date(_str(row, "dueDate")),
        created_at=_str(row, "createdAt"),
        updated_at=_str(row, "updatedAt"),
        start_time=normalize_time(_str(row, "startTime")),
        end_time=normalize_time(_str(row, "endTime")),
    )


def _post(url: str, payload: dict[str, Any]) -> str:
    # Apps Script は POST に 302 を返す。urllib はリダイレクト先を GET で取りに行く。
    if urlparse(url).scheme != "https":
        raise TodoError("not_configured")
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(  # noqa: S310 (https のみ許可済み)
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "text/plain;charset=utf-8", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        logger.error("apps-script status %s", error.code)
        raise TodoError("request_failed") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        logger.error("apps-script request %s", type(error).__name__)
        raise TodoError("request_failed") from error


def _call(body: dict[str, Any]) -> dict[str, Any]:
    config = _config()
    if config is None:
        raise TodoError("not_configured")
    url, secret = config

    text = _post(url, {"secret": secret, **body})
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        logger.error("apps-script invalid html=%s len=%d", text.startswith("<"), len(text))
        raise TodoError("invalid_response") from error
    if not isinstance(data, dict):
        raise TodoError("invalid_response")
    result: dict[str, Any] = data  # type: ignore[assignment]
    if not result.get("ok"):
        error = result.get("error")
        raise TodoError(error if isinstance(error, str) and error else "request_failed")
    return result


def _sort(todos: list[Todo]) -> list[Todo]:
    return sorted(todos, key=lambda todo: (todo.due_date, todo.start_time, todo.created_at))


def list_todos() -> TodoList | None:
    """未設定なら None を返す。"""
    if not is_configured():
        return None
    data = _call({"action": "list"})
    raw = data.get("todos")
    items: list[object] = raw if isinstance(raw, list) else []  # type: ignore[assignment]
    todos = [todo for item in items if (todo := _as_todo(item)) is not None]
    return TodoList(todos=_sort(todos), spreadsheet_url=_as_sheet_url(data.get("spreadsheetUrl")))


def get_todo(todo_id: str) -> TodoDetail | None:
    """未設定なら None を返す。"""
    if not is_configured():
        return None
    data = _call({"action": "get", "id": todo_id})
    return TodoDetail(
        todo=_as_todo(data.get("todo")),
        spreadsheet_url=_as_sheet_url(data.get("spreadsheetUrl")),
    )


def create_todo(todo_input: TodoInput) -> Todo:
    data = _call({"action": "create", "todo": todo_input.as_payload()})
    todo = _as_todo(data.get("todo"))
    if todo is None:
        raise TodoError("invalid_response")
    return todo


def update_todo(todo_id: str, todo_input: TodoInput) -> Todo:
    data = _call({"action": "update", "todo": {"id": todo_id, **todo_input.as_payload()}})
    todo = _as_todo(data.get("todo"))
    if todo is None:
        raise TodoError("invalid_response")
    return todo


def delete_todo(todo_id: str) -> None:
    _call({"action": "delete", "id": todo_id})
