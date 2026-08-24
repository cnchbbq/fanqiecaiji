"""Re-fetch LOCKED chapters through the user's real browser (kimi-webbridge).

Anonymous headless Chrome only gets a truncated preview for isChapterLock
chapters; the user's logged-in browser session serves the full body. This
script drives that browser via the local bridge daemon (127.0.0.1:10086),
extracts the reader paragraphs, decodes the awesome-font obfuscation and
overwrites the truncated txt files written by fetch_book_txt.py.

Usage:
  python src/fetch_locked_bridge.py --book_id 7312284369740106814
"""
from __future__ import annotations
import argparse, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fetch_chapters as fc
import fetch_book_txt as fbt
import font_decode_text as fd

BRIDGE = "http://127.0.0.1:10086/command"
SESSION = "fanqie-book"
MIN_FULL_CHARS = 200  # below this the page likely still shows the preview


def bridge(action: str, args: dict) -> dict:
    body = json.dumps({"action": action, "args": args, "session": SESSION}).encode()
    req = urllib.request.Request(BRIDGE, data=body, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())


def fetch_dir_locked(book_id: str) -> list[tuple]:
    """(item_id, title, order, is_locked) sorted by order."""
    js = fc._req(fc.API_BASE + book_id)
    data = json.loads(js)["data"]
    rows = []
    for vol in data.get("chapterListWithVolume") or []:
        for it in vol:
            rows.append((str(it["itemId"]), it.get("title", ""),
                         int(it.get("realChapterOrder", 0)), bool(it.get("isChapterLock"))))
    rows.sort(key=lambda x: x[2])
    return rows


def get_woff2_url() -> str:
    """Grab the awesome-font woff2 URL out of the open reader page."""
    code = "JSON.stringify((document.documentElement.innerHTML.match(/https:[^\"'\\\\]+[.]woff2/)||[null])[0])"
    r = bridge("evaluate", {"code": code})
    if not r.get("ok"):
        raise RuntimeError(f"bridge evaluate failed: {r}")
    wurl = json.loads(r["data"]["value"])
    if not wurl:
        raise RuntimeError("no woff2 url found in page")
    return wurl


def extract_reader_text() -> str:
    code = ('JSON.stringify(Array.from(document.querySelectorAll(".muye-reader-content p"))'
            '.map(p=>p.textContent).join("\\u0001"))')
    r = bridge("evaluate", {"code": code})
    if not r.get("ok"):
        raise RuntimeError(f"bridge evaluate failed: {r}")
    return json.loads(r["data"]["value"]).replace(chr(1), "\n")


def page_title() -> str:
    r = bridge("evaluate", {"code": "document.title"})
    return r["data"]["value"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--book_id", required=True)
    ap.add_argument("--only", type=int, nargs="+", help="restrict to these chapter indexes")
    args = ap.parse_args()

    rows = fetch_dir_locked(args.book_id)
    locked = [(i, item, t) for i, (item, t, order, lock) in enumerate(rows, start=1) if lock]
    print(f"[dir] {len(rows)} chapters; locked: {len(locked)}")
    if args.only:
        locked = [r for r in locked if r[0] in args.only]
        print(f"[only] {[r[0] for r in locked]}")

    out_dir = os.path.join(fbt.BOOKS_DIR, fbt.safe_name(fbt.fetch_book_title(args.book_id)))
    if not os.path.isdir(out_dir):
        raise RuntimeError(f"book folder not found: {out_dir}")
    print(f"[out] {out_dir}")

    bridge("navigate", {"url": f"https://fanqienovel.com/reader/{locked[0][1]}?enter_from=page",
                        "newTab": True})
    time.sleep(5)
    wurl = get_woff2_url()
    fhash = re.search(r"/([0-9a-f]+)\.woff2", wurl)
    fhash = fhash.group(1) if fhash else "unknown"
    req = urllib.request.Request(wurl, headers={"User-Agent": "Mozilla/5.0"})
    woff2 = urllib.request.urlopen(req, timeout=30).read()
    print(f"[font] {fhash} {len(woff2)} bytes")

    done, failed = 0, 0
    for i, item_id, ch_title in locked:
        fpath = os.path.join(out_dir, f"{i:03d}_{fbt.safe_name(ch_title)}.txt")
        ok = False
        for attempt in range(3):
            try:
                bridge("navigate", {"url": f"https://fanqienovel.com/reader/{item_id}?enter_from=page"})
                time.sleep(4)
                # guard against extracting the previous chapter before the new one loads
                if ch_title not in page_title():
                    raise RuntimeError(f"page not loaded: title={page_title()!r}")
                txt = extract_reader_text()
                if not txt or len(txt) < MIN_FULL_CHARS:
                    raise RuntimeError(f"content too short ({len(txt)} chars) - preview?")
                dec = fd.decode_text(txt, woff2, fhash)
                pua = sum(1 for c in dec if 0xE000 <= ord(c) <= 0xF8FF)
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(dec)
                print(f"[ok] {i}/{len(rows)} {ch_title} chars={len(dec)} pua={pua}")
                done += 1
                ok = True
                break
            except Exception as e:  # noqa: BLE001 - retry transient page-load errors
                wait = [3, 6, 10][attempt]
                print(f"[retry {attempt + 1}/3] {i} {ch_title}: {e}; wait {wait}s")
                time.sleep(wait)
        if not ok:
            failed += 1
            print(f"[FAIL] {i} {ch_title}")
        time.sleep(2.5)

    bridge("close_session", {})
    print(f"\n[done] ok={done} failed={failed} dir={out_dir}")


if __name__ == "__main__":
    main()
