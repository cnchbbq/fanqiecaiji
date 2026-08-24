"""Fetch a book's plaintext metadata.

PRIMARY source: ``/api/book/info?bookId=...`` — returns PLAINTEXT ``bookName`` /
``authorName`` / ``status`` / ``wordNumber`` / ``readCount`` (NOT font-encrypted,
unlike the rank list API). This endpoint is reliable and not rate-limited the way
the SSR detail page (``/page/<id>``) sometimes is.

FALLBACK source: the SSR detail page ``/page/<id>`` (HTML), parsed for the same
fields plus ``tags`` (the book/info endpoint does not expose tags). Used only when
book/info is unavailable or when tags are explicitly needed.
"""

import re
import json
import urllib.parse
import http_client
import normalize

BOOK_INFO_API = "https://fanqienovel.com/api/book/info"


def fetch_book_info(book_id, timeout=20):
    """Return plaintext metadata dict for a book_id via the JSON API.

    Keys: title, author, author_id, status (raw int str), status_text,
          word_count, read_count. Returns {} on failure.
    """
    url = BOOK_INFO_API + "?" + urllib.parse.urlencode({"bookId": str(book_id)})
    try:
        data = http_client.fetch_json(url, timeout=timeout)
    except Exception:  # noqa: BLE001
        return {}
    d = (data or {}).get("data") or {}
    if not d:
        return {}
    status_raw = str(d.get("status", ""))
    return {
        "title": d.get("bookName") or "",
        "author": d.get("authorName") or "",
        "author_id": str(d.get("authorId", "") or d.get("creatorId", "") or ""),
        "status": status_raw,
        "status_text": _status_text(status_raw),
        "word_count": normalize.parse_count(d.get("wordNumber") or "0"),
        "read_count": normalize.parse_count(d.get("readCount") or "0"),
    }


def _status_text(status_raw):
    # book/info: 1 -> 已完结, 0/2 -> 连载中 (observed)
    if status_raw == "1":
        return "已完结"
    if status_raw in ("0", "2"):
        return "连载中"
    return ""


def parse_detail(html):
    """Parse the SSR detail page (/page/<id>) for plaintext fields + tags.

    Used as a fallback / for tags (book/info does not expose tags).
    """
    title = ""
    m = re.search(r'class="info-name"[^>]*>\s*<h1[^>]*>(.*?)</h1>', html, re.S)
    if not m:
        m = re.search(r'class="info-name"[^>]*>(.*?)</div>', html, re.S)
    if m:
        title = normalize.clean_text(m.group(1))

    author = ""
    m = re.search(r'class="author-name-text"[^>]*>(.*?)</', html, re.S)
    if m:
        author = normalize.clean_text(m.group(1))

    author_id = ""
    m = re.search(r'/author-page/(\d+)', html)
    if m:
        author_id = m.group(1)

    tags = []
    m = re.search(r'class="info-label"[^>]*>(.*?)</div>', html, re.S)
    if m:
        spans = re.findall(r'<span[^>]*>(.*?)</span>', m.group(1), re.S)
        tags = [normalize.clean_text(s) for s in spans if normalize.clean_text(s)]

    word_count = 0
    m = re.search(r'"wordNumber"\s*:\s*"?(\d+)"?', html)
    if m:
        word_count = int(m.group(1))
    else:
        m = re.search(r'(\d+(?:\.\d+)?)</span>\s*<span[^>]*>万字</span>', html)
        if m:
            word_count = normalize.parse_wordcount(m.group(1) + "万字")

    status = ""
    for t in tags:
        if "完结" in t or "连载" in t:
            status = t
            break

    return {
        "title": title,
        "author": author,
        "author_id": author_id,
        "tags": tags,
        "word_count": word_count,
        "status": status,
    }
