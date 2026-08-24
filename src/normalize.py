"""Normalize scraped strings into typed values (counts with 万/亿, status, time)."""

import re
from datetime import datetime

_CN_UNIT = {"万": 10**4, "w": 10**4, "亿": 10**8}


def clean_text(s):
    """Strip HTML tags, HTML comments and surrounding whitespace."""
    if s is None:
        return ""
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return s.strip()


def parse_count(s):
    """'31.6万' -> 316000 ; '1.2亿' -> 120000000 ; '12345' -> 12345 ; '' -> 0."""
    if not s:
        return 0
    s = clean_text(s)
    m = re.search(r"([\d.]+)\s*(万|亿|w)?", s)
    if not m:
        return 0
    num = float(m.group(1))
    unit = m.group(2)
    if unit in ("万", "w"):
        num *= 10**4
    elif unit == "亿":
        num *= 10**8
    return int(round(num))


def parse_wordcount(s):
    """Alias for parse_count, used for '66.6万字' style word counts."""
    return parse_count(s)


def parse_status(s):
    s = clean_text(s)
    if "完结" in s:
        return "已完结"
    if "连载" in s:
        return "连载中"
    return s


def parse_datetime(s):
    """'2026-07-23 01:57' -> datetime ; unix-seconds string -> datetime ; else None."""
    if not s:
        return None
    s = clean_text(s)
    if s.isdigit():
        try:
            return datetime.fromtimestamp(int(s))
        except Exception:  # noqa: BLE001
            return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:  # noqa: BLE001
            continue
    return None
