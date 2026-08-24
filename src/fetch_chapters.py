"""Collect novel chapter body text and decode the obfuscation font.

Pipeline per chapter:
  1. GET /api/reader/directory/detail?bookId=...  -> ordered chapter itemIds
  2. For each itemId (first --limit chapters):
       a. render the reader page with headless Chrome (--dump-dom)  [passes secsdk]
       b. extract paragraph text from .muye-reader-content-16
       c. download the awesome-font woff2 and decode PUA -> real Chinese
       d. persist to fanqie_text.db + a JSON export
  3. anti-bot: random 1.5-3.5s delay, UA rotation, <=3 retries (2/4/8s backoff)
  4. resume: skip chapters already in the DB unless --force

Usage:
  python src/fetch_chapters.py --book_id 7430423153349757976 --limit 10
"""
from __future__ import annotations
import argparse, os, sys, json, time, random, sqlite3, subprocess, urllib.request, re
from lxml import html as lxml_html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import font_decode_text as fd

CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
DB_PATH = os.path.join(ROOT, "fanqie_text.db")
OUT_DIR = os.path.join(ROOT, "output")
os.makedirs(OUT_DIR, exist_ok=True)

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]
API_BASE = "https://fanqienovel.com/api/reader/directory/detail?bookId="


def _req(url, timeout=30, binary=False):
    ua = random.choice(UA_POOL)
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Referer": "https://fanqienovel.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def fetch_directory(book_id: str):
    """Return ordered list of (item_id, title, volume_name, order)."""
    js = _req(API_BASE + book_id)
    data = json.loads(js)["data"]
    vols = data.get("chapterListWithVolume") or []
    rows = []
    for vol in vols:
        for it in vol:
            rows.append((str(it["itemId"]), it.get("title", ""), it.get("volume_name", ""),
                         int(it.get("realChapterOrder", 0))))
    rows.sort(key=lambda x: x[3])
    return rows


def render_chapter(item_id: str) -> str:
    """Render the reader DOM via headless Chrome and return the HTML string."""
    url = f"https://fanqienovel.com/reader/{item_id}?enter_from=page"
    dom = os.path.join(OUT_DIR, f"_dom_{item_id}.html")
    cmd = (f'"{CHROME}" --headless=old --no-sandbox --disable-gpu '
           f'--disable-dev-shm-usage --virtual-time-budget=8000 '
           f'--dump-dom "{url}" > "{dom}"')
    try:
        subprocess.run(cmd, shell=True, check=True, timeout=90)
        raw = open(dom, encoding="utf-8", errors="replace").read()
    finally:
        try:
            os.remove(dom)
        except OSError:
            pass
    return raw


def extract_chapter(raw: str):
    tree = lxml_html.fromstring(raw)
    ps = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' muye-reader-content-16 ')]//p")
    return "\n".join(p.text_content() for p in ps)


def decode_chapter(raw: str, content: str):
    wurl = fd.extract_woff2_url(raw)
    if not wurl:
        return content, None
    wb = _req(wurl, binary=True, timeout=30)
    fhash = re.search(r'/([0-9a-f]+)\.woff2', wurl)
    fhash = fhash.group(1) if fhash else "unknown"
    decoded = fd.decode_text(content, wb, fhash)
    return decoded, fhash


def save_chapter(db, book_id, idx, item_id, title, content, raw):
    cur = db.cursor()
    cur.execute(
        """INSERT OR REPLACE INTO chapters
           (book_id, chapter_index, chapter_id, chapter_title, content, word_count, fetched_at, raw_content)
           VALUES (?,?,?,?,?,?,?,?)""",
        (book_id, idx, item_id, title, content, len(content),
         time.strftime("%Y-%m-%d %H:%M:%S"), raw),
    )
    db.commit()


def init_db(db):
    db.execute(
        """CREATE TABLE IF NOT EXISTS chapters (
            book_id TEXT, chapter_index INTEGER, chapter_id TEXT,
            chapter_title TEXT, content TEXT, word_count INTEGER,
            fetched_at TEXT, raw_content TEXT,
            PRIMARY KEY (book_id, chapter_index))"""
    )
    # migration: add raw_content if an older schema lacks it
    cols = [r[1] for r in db.execute("PRAGMA table_info(chapters)")]
    if "raw_content" not in cols:
        db.execute("ALTER TABLE chapters ADD COLUMN raw_content TEXT")
    db.commit()


def already_done(db, book_id, idx, force):
    if force:
        return False
    cur = db.cursor()
    cur.execute("SELECT 1 FROM chapters WHERE book_id=? AND chapter_index=?", (book_id, idx))
    return cur.fetchone() is not None


def redecode_from_db(db, book_id):
    """Re-decode stored raw_content with the current decoder (no re-fetch).

    Useful after improving font_decode_text: updates `content` for all rows that
    have raw_content, without hitting the network.
    """
    cur = db.cursor()
    cur.execute("SELECT chapter_index, chapter_title, raw_content FROM chapters "
                "WHERE book_id=? AND raw_content IS NOT NULL", (book_id,))
    rows = cur.fetchall()
    print(f"[redecode] {len(rows)} rows with raw_content for book {book_id}")
    updated = 0
    for idx, title, raw in rows:
        if not raw:
            continue
        # offline, table-only re-decode (no woff2 / network needed)
        decoded = fd.decode_table_only(raw)
        cur.execute("UPDATE chapters SET content=?, word_count=? WHERE book_id=? AND chapter_index=?",
                    (decoded, len(decoded), book_id, idx))
        updated += 1
    db.commit()
    print(f"[redecode] updated {updated} rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book_id", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--resume", action="store_true", help="skip chapters already in DB")
    ap.add_argument("--force", action="store_true", help="re-fetch even if present")
    ap.add_argument("--redecompose", action="store_true",
                    help="re-decode raw_content already in DB (no network)")
    ap.add_argument("--db", default=DB_PATH)
    args = ap.parse_args()

    db = sqlite3.connect(args.db)
    init_db(db)

    if args.redecompose:
        redecode_from_db(db, args.book_id)
        db.close()
        return

    rows = fetch_directory(args.book_id)
    print(f"[dir] total chapters: {len(rows)}; will fetch first {args.limit}")

    out_json = os.path.join(OUT_DIR, f"{args.book_id}_chapters.json")
    results = []
    done = 0
    for i, (item_id, title, vol, order) in enumerate(rows[: args.limit], start=1):
        if args.resume and already_done(db, args.book_id, i, args.force):
            print(f"[skip] chapter {i} {title} (already in DB)")
            continue
        ok = False
        for attempt in range(3):
            try:
                raw = render_chapter(item_id)
                content = extract_chapter(raw)      # raw PUA text
                if not content:
                    raise RuntimeError("empty body")
                decoded, fhash = decode_chapter(raw, content)
                save_chapter(db, args.book_id, i, item_id, title, decoded, content)
                results.append({"index": i, "title": title, "item_id": item_id,
                                "word_count": len(decoded), "font_hash": fhash})
                print(f"[ok] chapter {i}/{args.limit} {title}  chars={len(decoded)} font={fhash}")
                ok = True
                break
            except Exception as e:
                wait = [2, 4, 8][attempt]
                print(f"[retry {attempt+1}/3] chapter {i} {title}: {e}; wait {wait}s")
                time.sleep(wait)
        if not ok:
            print(f"[FAIL] chapter {i} {title} gave up after 3 retries")
        done += 1
        if i < args.limit:
            time.sleep(random.uniform(1.5, 3.5))

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    db.close()
    print(f"\n[done] fetched {done} chapters; DB={args.db}; JSON={out_json}")


if __name__ == "__main__":
    main()
