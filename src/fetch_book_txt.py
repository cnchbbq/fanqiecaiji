"""Collect a full book's chapter body text into one txt per chapter.

Output layout:
  data/raw/books/<book_title>/NNN_<chapter_title>.txt

Reuses the render + font-decode pipeline from fetch_chapters.py (headless
Chrome DOM -> PUA text -> static font-map decode). Resume-safe: chapters whose
txt already exists are skipped unless --force.

Usage:
  python src/fetch_book_txt.py --book_id 7312284369740106814
"""
from __future__ import annotations
import argparse, os, re, sys, time, random, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fetch_chapters as fc

BOOKS_DIR = os.path.join(ROOT, "data", "raw", "books")

INVALID_FS = re.compile(r'[\\/:*?"<>|\r\n\t]')


def fetch_book_title(book_id: str) -> str:
    """Pull the book name out of the book detail page."""
    raw = fc._req(f"https://fanqienovel.com/page/{book_id}")
    m = re.search(r'"bookName":"([^"]+)"', raw)
    if not m:
        raise RuntimeError(f"bookName not found on page for book {book_id}")
    return m.group(1)


def safe_name(title: str) -> str:
    name = INVALID_FS.sub("_", title).strip(" .")
    return name or f"chapter_{random.randint(1000, 9999)}"


def collect(book_id: str, limit: int, force: bool) -> tuple[str, list[dict]]:
    title = fetch_book_title(book_id)
    safe_title = safe_name(title)
    out_dir = os.path.join(BOOKS_DIR, safe_title)
    os.makedirs(out_dir, exist_ok=True)
    print(f"[book] {title} -> {out_dir}")

    rows = fc.fetch_directory(book_id)
    print(f"[dir] total chapters: {len(rows)}" + (f"; limit {limit}" if limit else ""))

    results = []
    failed = 0
    target = rows if not limit else rows[:limit]
    for i, (item_id, ch_title, vol, order) in enumerate(target, start=1):
        fname = f"{i:03d}_{safe_name(ch_title)}.txt"
        fpath = os.path.join(out_dir, fname)
        if os.path.exists(fpath) and not force:
            print(f"[skip] {i}/{len(target)} {ch_title} (exists)")
            continue
        ok = False
        for attempt in range(3):
            try:
                raw = fc.render_chapter(item_id)
                content = fc.extract_chapter(raw)   # raw PUA text
                if not content:
                    raise RuntimeError("empty body")
                decoded, fhash = fc.decode_chapter(raw, content)
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(decoded)
                results.append({"index": i, "file": fname, "word_count": len(decoded),
                                "font_hash": fhash})
                print(f"[ok] {i}/{len(target)} {ch_title} chars={len(decoded)} font={fhash}")
                ok = True
                break
            except Exception as e:  # noqa: BLE001 - retry transient render/net errors
                wait = [2, 4, 8][attempt]
                print(f"[retry {attempt + 1}/3] {i} {ch_title}: {e}; wait {wait}s")
                time.sleep(wait)
        if not ok:
            failed += 1
            print(f"[FAIL] {i} {ch_title} gave up after 3 retries")
        time.sleep(random.uniform(1.5, 3.5))

    print(f"\n[done] ok={len(results)} failed={failed} dir={out_dir}")
    return out_dir, results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book_id", required=True)
    ap.add_argument("--limit", type=int, default=0, help="fetch only first N (0 = all)")
    ap.add_argument("--force", action="store_true", help="overwrite existing txt")
    args = ap.parse_args()
    collect(args.book_id, args.limit, args.force)


if __name__ == "__main__":
    main()
