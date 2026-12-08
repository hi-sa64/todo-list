"""期日の前日に、LINE でやることを知らせる。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from todo_app import line, todos
from todo_app.dates import add_days, format_due_date, today_in_tokyo
from todo_app.times import event_time

ReminderStatus = Literal["sent", "already_sent", "nothing_due", "line_not_configured"]


@dataclass(frozen=True)
class ReminderResult:
    status: ReminderStatus
    target_date: str
    count: int


def build_message(due: list[todos.Todo], target_date: str) -> str:
    lines = [f"【明日の予定】{format_due_date(target_date)}", ""]
    for todo in sorted(due, key=_time_of):
        when = _time_of(todo)
        lines.append(f"・{when} {todo.title}" if when else f"・{todo.title}")
    lines += ["", f"全{len(due)}件"]
    text = "\n".join(lines)
    if len(text) > line.MAX_TEXT_LENGTH:
        text = text[: line.MAX_TEXT_LENGTH - 2] + "\n…"
    return text


def _time_of(todo: todos.Todo) -> str:
    when = event_time(todo.start_time, todo.end_time, todo.title, todo.content)
    return when.label if when else ""


def retry_key_for(target_date: str) -> str:
    """同じ日の通知には同じキーを使い、実行が重複しても二重に送らない。"""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"todo-list/line-reminder/{target_date}"))


def send_tomorrow_reminder(now: datetime | None = None) -> ReminderResult:
    """明日（日本時間）が期日のやることを、まとめて1通で送る。

    Raises:
        todos.TodoError: スプレッドシートを読めなかったとき
        line.LineError: LINE に送れなかったとき
    """
    target_date = add_days(today_in_tokyo(now), 1)

    config = line.line_config()
    if config is None:
        return ReminderResult("line_not_configured", target_date, 0)

    result = todos.list_todos()
    if result is None:
        raise todos.TodoError("not_configured")

    due = [todo for todo in result.todos if todo.due_date == target_date]
    if not due:
        return ReminderResult("nothing_due", target_date, 0)

    sent = line.push_text(config, build_message(due, target_date), retry_key_for(target_date))
    return ReminderResult("sent" if sent else "already_sent", target_date, len(due))
