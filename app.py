"""やることリスト（Flask）。データは Google スプレッドシートに Apps Script 経由で保存する。"""

from __future__ import annotations

import hmac
import logging
import re
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from todo_app import line, reminders, todos
from todo_app.calendar import (
    WEEKDAY_LABELS,
    CalendarItem,
    build_ics,
    build_month,
    google_event_url,
    google_subscribe_url,
    parse_month,
    shift_month,
    todo_time,
    webcal_url,
)
from todo_app.dates import due_status, format_due_date, is_valid_date, today_in_tokyo
from todo_app.env import env
from todo_app.search import matches_keyword, normalize_query
from todo_app.times import normalize_time, to_minutes

# ローカル開発用。Vercel では管理画面の環境変数が使われる（ファイルが無ければ何もしない）。
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env.local")
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.jinja_env.filters["due_date"] = format_due_date  # type: ignore[index]

UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
LIST_DESCRIPTION = "登録したやることを、期日が近い順に表示します。"
CALENDAR_DESCRIPTION = (
    "期日ごとの予定をカレンダーで確認し、GoogleカレンダーやAppleカレンダーへ登録できます。"
)
NOT_CONFIGURED = "Google スプレッドシートへの接続がまだ設定されていません。"

STATUS_LABELS = {
    "overdue": "期限超過",
    "today": "今日",
    "tomorrow": "明日",
    "upcoming": "予定",
}


@app.before_request
def check_same_origin() -> None:
    """別サイトからのフォーム送信（CSRF）を拒否する。"""
    if request.method != "POST":
        return
    source = request.headers.get("Origin") or request.headers.get("Referer")
    if not source or urlparse(source).netloc != request.host:
        abort(403)


def read_fields() -> todos.TodoInput:
    return todos.TodoInput(
        title=request.form.get("title", "").strip(),
        content=request.form.get("content", "").strip(),
        due_date=request.form.get("dueDate", "").strip(),
        start_time=request.form.get("startTime", "").strip(),
        end_time=request.form.get("endTime", "").strip(),
    )


def validate(fields: todos.TodoInput) -> str | None:
    if not fields.title:
        return "タイトルを入力してください。"
    if len(fields.title) > 100:
        return "タイトルは100文字以内にしてください。"
    if len(fields.content) > 2000:
        return "内容は2000文字以内にしてください。"
    if not is_valid_date(fields.due_date):
        return "期日を選んでください。"
    start, end = normalize_time(fields.start_time), normalize_time(fields.end_time)
    if (fields.start_time and not start) or (fields.end_time and not end):
        return "時刻は「19:00」のように入力してください。"
    if end and not start:
        return "終了時刻を入れるときは、開始時刻も入力してください。"
    if start and end and to_minutes(end) <= to_minutes(start):
        return "終了時刻は開始時刻より後にしてください。"
    return None


def normalized(fields: todos.TodoInput) -> todos.TodoInput:
    return replace(
        fields,
        start_time=normalize_time(fields.start_time),
        end_time=normalize_time(fields.end_time),
    )


def save_error(error: todos.TodoError) -> str:
    logger.error("todo-save %s", error.code)
    messages = {
        "not_configured": NOT_CONFIGURED,
        "invalid_todo": "タイトルと期日を確認してください。",
        "unauthorized": "スプレッドシートへの接続が拒否されました。",
        "not_found": "このやることは見つかりませんでした。一覧を更新してください。",
    }
    return messages.get(
        error.code, "保存できませんでした。しばらくしてからもう一度お試しください。"
    )


@app.get("/")
def index() -> str:
    try:
        result = todos.list_todos()
    except todos.TodoError as error:
        logger.error("todo-list %s", error.code)
        return render_template("index.html", description=LIST_DESCRIPTION, load_error=True)

    if result is None:
        return render_template("index.html", description=LIST_DESCRIPTION, not_configured=True)

    today = today_in_tokyo()
    query = normalize_query(request.args.get("q", ""))
    listed = [
        {"todo": todo, "status": due_status(todo.due_date, today), "time": todo_time(todo)}
        for todo in result.todos
    ]
    items = [
        item
        for item in listed
        if matches_keyword(
            query,
            item["todo"].title,
            item["todo"].content,
            item["todo"].due_date,
            format_due_date(item["todo"].due_date),
            STATUS_LABELS[item["status"]],
            due_date=item["todo"].due_date,
        )
    ]
    counts = {
        key: sum(1 for item in items if item["status"] == key)
        for key in ("overdue", "today", "tomorrow")
    }
    return render_template(
        "index.html",
        description=LIST_DESCRIPTION,
        items=items,
        total=len(listed),
        query=query,
        counts=counts,
        labels=STATUS_LABELS,
        spreadsheet_url=result.spreadsheet_url,
    )


@app.route("/new", methods=["GET", "POST"])
def new_todo() -> str | Response:
    fields = todos.TodoInput(title="", content="", due_date="")
    error: str | None = None
    if request.method == "POST":
        fields = read_fields()
        error = validate(fields)
        if error is None:
            try:
                todos.create_todo(normalized(fields))
                return redirect(url_for("index"))
            except todos.TodoError as caught:
                error = save_error(caught)
    return render_template(
        "form.html",
        page_title="登録",
        heading="新しく登録",
        description="タイトル、内容、期日を書いて保存すると、Google スプレッドシートに残ります。",
        submit_label="登録する",
        fields=fields,
        error=error,
    )


@app.route("/todos/<todo_id>/edit", methods=["GET", "POST"])
def edit_todo(todo_id: str) -> str | Response:
    if not UUID_PATTERN.match(todo_id):
        abort(404)

    common = {
        "page_title": "編集",
        "heading": "編集",
        "description": "タイトル、内容、期日を変更して保存できます。",
        "submit_label": "変更を保存",
        "todo_id": todo_id,
    }

    if request.method == "POST":
        fields = read_fields()
        error = validate(fields)
        if error is None:
            try:
                todos.update_todo(todo_id, normalized(fields))
                return redirect(url_for("index"))
            except todos.TodoError as caught:
                error = save_error(caught)
        return render_template("form.html", fields=fields, error=error, **common)

    try:
        detail = todos.get_todo(todo_id)
    except todos.TodoError:
        return render_template(
            "form.html",
            notice="読み込めませんでした。しばらくしてからもう一度開いてください。",
            **common,
        )
    if detail is None:
        return render_template("form.html", notice=NOT_CONFIGURED, **common)
    if detail.todo is None:
        abort(404)

    fields = todos.TodoInput(
        title=detail.todo.title,
        content=detail.todo.content,
        due_date=detail.todo.due_date,
        start_time=detail.todo.start_time,
        end_time=detail.todo.end_time,
    )
    return render_template("form.html", fields=fields, error=None, **common)


@app.post("/todos/<todo_id>/delete")
def remove_todo(todo_id: str) -> Response:
    if not UUID_PATTERN.match(todo_id):
        abort(404)
    try:
        todos.delete_todo(todo_id)
    except todos.TodoError as error:
        if error.code != "not_found":
            logger.error("todo-delete %s", error.code)
            abort(502)
    return redirect(url_for("index"))


def calendar_items(rows: list[todos.Todo], today: str) -> list[CalendarItem]:
    items: list[CalendarItem] = []
    for todo in rows:
        when = todo_time(todo)
        google_url = google_event_url(todo.title, todo.content, todo.due_date, when)
        if google_url is None:
            continue
        items.append(
            CalendarItem(
                id=todo.id,
                title=todo.title,
                content=todo.content,
                due_date=todo.due_date,
                status=due_status(todo.due_date, today),
                google_url=google_url,
                time_label=when.label if when else "",
            )
        )
    return items


@app.get("/calendar")
def calendar_page() -> str:
    try:
        result = todos.list_todos()
    except todos.TodoError as error:
        logger.error("todo-calendar %s", error.code)
        return render_template(
            "calendar.html", description=CALENDAR_DESCRIPTION, load_error=True
        )
    if result is None:
        return render_template(
            "calendar.html", description=CALENDAR_DESCRIPTION, not_configured=True
        )

    today = today_in_tokyo()
    current = parse_month(today[:7])
    chosen = parse_month(request.args.get("month", "")) or current
    if chosen is None or current is None:
        abort(404)
    year, month = chosen
    month_key = f"{year:04d}-{month:02d}"
    items = calendar_items(result.todos, today)
    selected = request.args.get("day", "")
    if not selected.startswith(f"{month_key}-") or not is_valid_date(selected):
        selected = ""
    visible = [item for item in items if item.due_date.startswith(month_key)]
    if selected:
        visible = [item for item in visible if item.due_date == selected]
    visible.sort(key=lambda item: item.sort_key)
    ics_url = url_for("calendar_feed", _external=True)
    return render_template(
        "calendar.html",
        description=CALENDAR_DESCRIPTION,
        weeks=build_month(year, month, items, today),
        weekday_labels=WEEKDAY_LABELS,
        month_label=f"{year}年{month}月",
        month_key=month_key,
        prev_month=shift_month(year, month, -1),
        next_month=shift_month(year, month, 1),
        selected=selected,
        visible=visible,
        labels=STATUS_LABELS,
        ics_url=ics_url,
        google_subscribe=google_subscribe_url(ics_url),
        webcal=webcal_url(ics_url),
    )


@app.get("/calendar.ics")
def calendar_feed() -> Response:
    try:
        result = todos.list_todos()
    except todos.TodoError as error:
        logger.error("todo-calendar %s", error.code)
        abort(503)
    rows = [] if result is None else result.todos
    response = Response(build_ics(rows))
    response.headers["Content-Type"] = "text/calendar; charset=utf-8"
    response.headers["Content-Disposition"] = 'inline; filename="todo-list.ics"'
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/cron/line-reminder")
def line_reminder() -> tuple[dict[str, Any], int]:
    """Vercel Schedules から毎朝呼ばれ、明日が期日のやることを LINE で知らせる。"""
    expected = env("CRON_SECRET")
    if not expected:
        logger.error("line-reminder CRON_SECRET is not set")
        return {"ok": False, "error": "cron_secret_not_set"}, 503
    given = request.headers.get("Authorization", "")
    if not hmac.compare_digest(given.encode(), f"Bearer {expected}".encode()):
        return {"ok": False, "error": "unauthorized"}, 401

    try:
        result = reminders.send_tomorrow_reminder()
    except (todos.TodoError, line.LineError) as error:
        logger.error("line-reminder %s", error.code)
        return {"ok": False, "error": error.code}, 502

    logger.info(
        "line-reminder %s date=%s count=%d", result.status, result.target_date, result.count
    )
    return {
        "ok": True,
        "status": result.status,
        "date": result.target_date,
        "count": result.count,
    }, 200


@app.errorhandler(404)
def not_found(_error: Exception) -> tuple[str, int]:
    return render_template("not_found.html"), 404


if __name__ == "__main__":
    app.run(port=5000)  # デバッグ実行は `flask --app app run --debug`
