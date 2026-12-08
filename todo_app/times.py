"""予定の時刻。時刻欄の値と、タイトル・内容に書かれた「19:00～」などを扱う。"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_HH_MM = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")

# 「19:00」「19時」「19時半」「19時30分」「午後7時」「PM7:00」
_TIME = (
    r"(?P<{p}ampm>午前|午後|am|pm)?\s*"
    r"(?<![\d.:/])(?P<{p}hour>\d{{1,2}})"
    r"(?:(?::(?P<{p}min>\d{{2}}))|時(?:(?P<{p}half>半)|(?P<{p}jmin>\d{{1,2}})分)?)"
    r"(?![\d:/])(?!間)"
)
_RANGE = re.compile(
    _TIME.format(p="s") + r"(?:\s*(?:[~〜\-‐–—―－]|から)\s*(?:" + _TIME.format(p="e") + r"))?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TimeRange:
    """`end` が空なら開始時刻だけ決まっている。"""

    start: str
    end: str = ""

    @property
    def label(self) -> str:
        return f"{self.start}〜{self.end}" if self.end else f"{self.start}〜"


def normalize_time(value: str) -> str:
    """「9:05」「09:05:00」を「09:05」にそろえる。時刻でなければ空文字。"""
    match = _HH_MM.match(unicodedata.normalize("NFKC", value).strip())
    if match is None:
        return ""
    hour, minute = int(match[1]), int(match[2])
    if hour > 23 or minute > 59:
        return ""
    return f"{hour:02d}:{minute:02d}"


def to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _from_match(match: re.Match[str], p: str) -> str:
    hour = int(match[f"{p}hour"])
    minute = 30 if match[f"{p}half"] else int(match[f"{p}min"] or match[f"{p}jmin"] or 0)
    ampm = (match[f"{p}ampm"] or "").lower()
    if ampm in ("午後", "pm") and hour < 12:
        hour += 12
    elif ampm in ("午前", "am") and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return ""
    return f"{hour:02d}:{minute:02d}"


def find_time_range(text: str) -> TimeRange | None:
    """文章の中で最初に出てくる時刻（と「～21:00」のような終了時刻）を読み取る。"""
    folded = unicodedata.normalize("NFKC", text)
    for match in _RANGE.finditer(folded):
        start = _from_match(match, "s")
        if not start:
            continue
        end = _from_match(match, "e") if match["ehour"] else ""
        inherits_pm = match["sampm"] and not match["eampm"] and int(end[:2] or 99) < 12
        if end and inherits_pm and to_minutes(end) < to_minutes(start):
            end = f"{int(end[:2]) + 12:02d}{end[2:]}"  # 「午後7時～9時」の 9時 も午後
        return TimeRange(start, end)
    return None


def event_time(start_time: str, end_time: str, *texts: str) -> TimeRange | None:
    """時刻欄を優先し、空ならタイトル・内容の順に読み取る。どこにも無ければ終日。"""
    start = normalize_time(start_time)
    if start:
        end = normalize_time(end_time)
        return TimeRange(start, end if end and end != start else "")
    for text in texts:
        found = find_time_range(text)
        if found is not None:
            return found
    return None
