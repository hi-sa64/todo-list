"""LINE Messaging API でのプッシュ通知。

LINE Notify は 2025年3月31日に終了したため、LINE 公式アカウントの Messaging API を使う。
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass

from todo_app.env import env

logger = logging.getLogger(__name__)

PUSH_URL = "https://api.line.me/v2/bot/message/push"
MAX_TEXT_LENGTH = 5000  # テキストメッセージ1通の上限
TIMEOUT_SECONDS = 20


class LineError(Exception):
    """LINE への送信の失敗。"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class LineConfig:
    channel_access_token: str
    user_id: str


def line_config() -> LineConfig | None:
    """未設定なら None を返す。"""
    token = env("LINE_CHANNEL_ACCESS_TOKEN")
    user_id = env("LINE_USER_ID")
    if not token or not user_id:
        return None
    return LineConfig(channel_access_token=token, user_id=user_id)


def push_text(config: LineConfig, text: str, retry_key: str) -> bool:
    """テキストを1通送る。送ったら True、同じ retry_key で送信済みなら False。

    retry_key（UUID）が同じ再送は LINE 側で重複として扱われ、二重に届かない。
    """
    body = json.dumps(
        {"to": config.user_id, "messages": [{"type": "text", "text": text[:MAX_TEXT_LENGTH]}]}
    ).encode("utf-8")
    request = urllib.request.Request(
        PUSH_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.channel_access_token}",
            "X-Line-Retry-Key": retry_key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):  # noqa: S310 (固定の https URL)
            return True
    except urllib.error.HTTPError as error:
        if error.code == 409:  # 同じ retry_key のリクエストは受付済み
            return False
        logger.error("line-push status %s", error.code)
        raise LineError("line_push_failed") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        logger.error("line-push request %s", type(error).__name__)
        raise LineError("line_push_failed") from error
