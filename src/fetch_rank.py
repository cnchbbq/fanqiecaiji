"""Parse the rank list page (server-rendered HTML) into structured items.

The list page font-encrypts the book title/author, but everything else we need
is plaintext: rank index, book_id (/page/<id>), author_id (/author-page/<id>),
readers (在读), status, latest chapter and update time. The clean title is filled
in later from the detail page (see fetch_detail).
"""

import re
import normalize

# One rank-book-item block per book. Capture lazily up to the next item start.
_ITEM_RE = re.compile(
    r'<div class="rank-book-item">(.*?)(?=<div class="rank-book-item">|\Z)', re.S
)


def parse_rank_list(html, channel, rank_type, cat_id, cat_name):
    blocks = _ITEM_RE.findall(html)
    if not blocks:  # fallback: naive split
        blocks = html.split('<div class="rank-book-item">')[1:]

    items = []
    for idx, blk in enumerate(blocks, start=1):
        m = re.search(r'<a href="/page/(\d+)"', blk)
        if not m:
            continue
        book_id = m.group(1)

        m = re.search(r'class="book-item-index"[^>]*>.*?<h1[^>]*>(\d+)</h1>', blk, re.S)
        rank_pos = int(m.group(1)) if m else idx

        m = re.search(r'/author-page/(\d+)', blk)
        author_id = m.group(1) if m else ""

        m = re.search(r'class="book-item-count"[^>]*>(.*?)</(?:span|div)>', blk, re.S)
        readers = normalize.parse_count(m.group(1)) if m else 0

        m = re.search(r'class="book-item-footer-status"[^>]*>(.*?)</span>', blk, re.S)
        status = normalize.parse_status(m.group(1)) if m else ""

        m = re.search(r'class="book-item-footer-last"[^>]*>(.*?)</span>', blk, re.S)
        latest_chapter = normalize.clean_text(m.group(1)) if m else ""
        latest_chapter = re.sub(r"^最近更新[:：]", "", latest_chapter)

        m = re.search(r'class="book-item-footer-time"[^>]*>(.*?)</span>', blk, re.S)
        latest_update = normalize.parse_datetime(m.group(1)) if m else None

        items.append(
            {
                "rank_pos": rank_pos,
                "book_id": book_id,
                "author_id": author_id,
                "channel": channel,
                "rank_type": rank_type,
                "cat_id": cat_id,
                "cat_name": cat_name,
                "readers": readers,
                "status": status,
                "latest_chapter": latest_chapter,
                "latest_update": latest_update,
                "title": None,
                "author": None,
                "tags": None,
                "word_count": None,
                "detail_url": f"https://fanqienovel.com/page/{book_id}",
            }
        )
    return items
