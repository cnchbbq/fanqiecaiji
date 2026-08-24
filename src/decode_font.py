"""Decode fanqienovel's font-obfuscated title/author via a bootstrap map.

The rank API returns ``bookName`` / ``author`` with Private-Use-Area (PUA)
codepoints (font-confused). The SAME real characters appear in plaintext on the
book's detail page (``.info-name h1`` / ``.author-name-text``). By aligning the
encrypted string with its detail plaintext we build a ``PUA -> char`` map that
is valid for the current font, then decode any string.

This is the lightweight path (no per-book detail fetch needed for the title);
the detail page is only used to bootstrap a handful of books per board.
"""

PUA_MIN, PUA_MAX = 0xE000, 0xF8FF

RANK_API = "https://fanqienovel.com/api/rank/category/list"
APP_ID = "2503"
RANK_LIST_TYPE = "3"


def is_pua(ch):
    o = ord(ch)
    return PUA_MIN <= o <= PUA_MAX


def build_font_map(pairs):
    """Build ``{pua_char: real_char}`` from ``(encrypted, plaintext)`` pairs.

    Each pair is character-aligned (the API and detail strings have equal
    length; plain chars stay identical, PUA codepoints map to the real char).
    """
    mp = {}
    for enc, plain in pairs:
        if not enc or not plain or len(enc) != len(plain):
            continue
        for e, p in zip(enc, plain):
            if is_pua(e):
                mp[e] = p
    return mp


def decode(text, font_map):
    """Return ``(decoded_text, undecoded_bool)``.

    Unknown PUA codepoints are left as-is; callers can flag/fallback on them.
    """
    if not text:
        return text, False
    out = []
    undecoded = False
    for c in text:
        if is_pua(c):
            if c in font_map:
                out.append(font_map[c])
            else:
                out.append(c)
                undecoded = True
        else:
            out.append(c)
    return "".join(out), undecoded


def needs_decode(text, font_map):
    if not text:
        return False
    return any(is_pua(c) and c not in font_map for c in text)


def fetch_board_api(gender, rank_mold, cat_id, limit=10, max_pages=10):
    """Paginate the internal rank API; return (items, total_num).

    Each item carries the encrypted title/author plus plaintext metrics
    (rank, readers, word_count, author_id, latest chapter/update).
    """
    import http_client  # local import to avoid circulars at module load
    items = []
    total = 0
    for page in range(max_pages):
        offset = page * limit
        params = {
            "app_id": APP_ID,
            "rank_list_type": RANK_LIST_TYPE,
            "offset": str(offset),
            "limit": str(limit),
            "category_id": str(cat_id),
            "gender": str(gender),
            "rankMold": str(rank_mold),
            "rank_version": "",
        }
        data = http_client.fetch_json(RANK_API, params)
        payload = (data or {}).get("data", {})
        bl = payload.get("book_list") or []
        if page == 0:
            total = int(payload.get("total_num") or 0)
        if not bl:
            break
        for b in bl:
            items.append(
                {
                    "book_id": str(b.get("bookId", "")),
                    "rank_pos": int(b.get("currentPos") or 0),
                    "title_enc": b.get("bookName", "") or "",
                    "author_enc": b.get("author", "") or "",
                    "readers": _to_int(b.get("read_count") or b.get("readCount") or "0"),
                    "word_count": _to_int(b.get("wordNumber") or 0),
                    "author_id": str(b.get("uid", "") or ""),
                    "latest_chapter": b.get("lastChapterTitle", "") or "",
                    "latest_update": b.get("lastChapterUpdateTime"),
                    "detail_url": f"https://fanqienovel.com/page/{b.get('bookId', '')}",
                }
            )
        if total and len(items) >= total:
            break
    return items, total


def _to_int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def selftest():
    """Offline regression test for the font-fallback decode path.

    Builds a synthetic PUA->char map and verifies build_font_map / decode /
    needs_decode behave correctly without any network access.
    """
    # synthetic: 3 PUA codepoints mapping to real chinese chars
    pua = ["\ue123", "\ue456", "\ue789"]
    real = ["小", "说", "王"]
    enc = "".join(pua)
    plain = "".join(real)
    fmap = build_font_map([(enc, plain)])
    assert len(fmap) == 3, f"map size {len(fmap)} != 3"
    assert fmap["\ue123"] == "小"

    decoded, undec = decode(enc, fmap)
    assert decoded == plain, f"decode {decoded!r} != {plain!r}"
    assert undec is False

    # mixed string with known PUA decoded, plain chars preserved
    mixed = "前" + "\ue123" + "言"
    d2, u2 = decode(mixed, fmap)
    assert d2 == "前小言", f"mixed decode {d2!r}"
    assert u2 is False

    # unknown PUA (within range, not mapped) -> undecoded True, char preserved
    d3, u3 = decode("\ue999", fmap)
    assert u3 is True and d3 == "\ue999"

    assert needs_decode("\ue123", fmap) is False
    assert needs_decode("\ue999", fmap) is True
    assert needs_decode("纯中文", fmap) is False
    print("[selftest] OK  font-fallback decode path verified (3 maps, decode/needs_decode correct)")


if __name__ == "__main__":
    selftest()
