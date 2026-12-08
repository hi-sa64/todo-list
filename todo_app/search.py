"""一覧のキーワード検索。空白区切りの語はすべて含むものだけ残す。

期日は「12月9日」「12月09日」「12/9」「12/09」のように月日で探せる。
年を書いたときだけ、その年の予定に限る。
"""

from __future__ import annotations

import re
import unicodedata

_DATE_TERMS = (
    re.compile(r"^(?P<year>\d{4})年(?P<month>\d{1,2})月(?P<day>\d{1,2})日$"),
    re.compile(r"^(?P<month>\d{1,2})月(?P<day>\d{1,2})日$"),
    re.compile(r"^(?P<month>\d{1,2})月(?P<day>\d{1,2})$"),
    re.compile(r"^(?P<year>\d{4})[-/.](?P<month>\d{1,2})[-/.](?P<day>\d{1,2})$"),
    re.compile(r"^(?P<month>\d{1,2})/(?P<day>\d{1,2})/(?P<year>\d{4})$"),
    re.compile(r"^(?P<month>\d{1,2})/(?P<day>\d{1,2})$"),
    re.compile(r"^(?P<month>\d{1,2})-(?P<day>\d{1,2})$"),
)
_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def normalize_query(value: str, limit: int = 100) -> str:
    folded = unicodedata.normalize("NFKC", value)
    return " ".join(folded.split())[:limit].strip()


def _date_term(term: str) -> tuple[int | None, int, int] | None:
    for pattern in _DATE_TERMS:
        match = pattern.fullmatch(term)
        if match is None:
            continue
        month = int(match.group("month"))
        day = int(match.group("day"))
        if not (1 <= month <= 12 and 1 <= day <= 31):
            return None
        year = match.groupdict().get("year")
        return (int(year) if year else None), month, day
    return None


def _same_due_date(due_date: str, spec: tuple[int | None, int, int]) -> bool:
    match = _ISO_DATE.fullmatch(due_date)
    if match is None:
        return False
    year, month, day = (int(match[1]), int(match[2]), int(match[3]))
    wanted_year, wanted_month, wanted_day = spec
    if wanted_year is not None and wanted_year != year:
        return False
    return wanted_month == month and wanted_day == day


def matches_keyword(query: str, *parts: str, due_date: str = "") -> bool:
    terms = unicodedata.normalize("NFKC", query).casefold().split()
    if not terms:
        return True

    words: list[str] = []
    for term in terms:
        spec = _date_term(term)
        if spec is None:
            words.append(term)
        elif not _same_due_date(due_date, spec):
            return False

    if not words:
        return True
    haystack = "\n".join(unicodedata.normalize("NFKC", part) for part in parts).casefold()
    return all(word in haystack for word in words)
