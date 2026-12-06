"""やることリスト（Flask）。データは Google スプレッドシートに Apps Script 経由で保存する。"""

from __future__ import annotations

import hmac
import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from todo_app import line, reminders, todos
from todo_app.dates import due_status, format_due_date, is_valid_date, today_in_tokyo
from todo_app.env import env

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
    return None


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
    items = [{"todo": todo, "status": due_status(todo.due_date, today)} for todo in result.todos]
    counts = {
        key: sum(1 for item in items if item["status"] == key)
        for key in ("overdue", "today", "tomorrow")
    }
    return render_template(
        "index.html",
        description=LIST_DESCRIPTION,
        items=items,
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
                todos.create_todo(fields)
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
                todos.update_todo(todo_id, fields)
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
        title=detail.todo.title, content=detail.todo.content, due_date=detail.todo.due_date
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
