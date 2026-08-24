"""Orchestrate the daily rank collection across ALL boards.

Flow (Phase 2 — full rankings + full categories):
  for each target board (男频/女频 × 阅读榜/新书榜 × 全分类):
    1. fetch_board_api()  -> paginated internal rank API, 100 books/board
                            (encrypted title/author + plaintext metrics)
    2. decode titles/authors:
         - detail_meta=True : fetch /api/book/info per book -> plaintext title/
           author/status (reliable JSON, not font-encrypted)
         - detail_meta=False: bootstrap a PUA->char map from a few /api/book/info
           calls, decode all titles/authors, fallback to book/info only for leftovers
    3. normalize -> SQLite (rank_daily + books) -> per-board + combined export
    4. trend vs yesterday

注意：本脚本**只抓 /api/book/info 的明文指标，不抓题材标签(tags)**——tags 仅存在于
SSR 详情页 /page/<id>，在沙箱会被 WAF 限流。需要 tags 时请在本机运行
`python src/fetch_tags.py` 做一次性 backfill，避免拖慢/拖垮每日采集。

Run:  python src/pipeline.py [--light] [--board 古风世情] [--max-boards 3] [--delay 0.5]
"""

import json
import os
import sys
import time
import argparse
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import decode_font  # noqa: E402
import fetch_detail  # noqa: E402
import store  # noqa: E402
import normalize  # noqa: E402
import titles_freq_bridge  # noqa: E402

DB_PATH = os.path.join(ROOT, "fanqie_rank.db")
SNAP_DIR = os.path.join(ROOT, "data", "snapshots")
CONFIG = os.path.join(ROOT, "config", "categories.json")

CHANNEL_NAME = {0: "女频", 1: "男频"}
RANK_TYPE_NAME = {1: "新书榜", 2: "阅读榜"}


def load_targets():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)["targets"]


def trend_summary(tr):
    if not tr:
        return "（无昨日数据，趋势对比跳过）"
    lines = []
    for r in tr:
        if r["rank_delta"] is not None:
            arrow = "↑" if r["rank_delta"] > 0 else ("↓" if r["rank_delta"] < 0 else "→")
            rdelta = f"排名{arrow}{abs(r['rank_delta'])}"
        else:
            rdelta = "新上榜"
        rrd = r["readers_delta"]
        rrd_s = f"在读+{rrd}" if rrd is not None else ""
        lines.append(f"  #{r['rank_today']} {r['title']}  {rdelta} {rrd_s}")
    return "\n".join(lines) if lines else "（排名无变动）"


def run_one(target, detail_meta=True, delay=0.6, max_pages=10):
    gender = target["gender"]
    rank_mold = target["rank_mold"]
    cat_id = target["cat_id"]
    cat_name = target["cat_name"]
    board_tag = f"{gender}_{rank_mold}_{cat_id}"

    print(f"\n[*] 榜单: {CHANNEL_NAME[gender]}·{RANK_TYPE_NAME[rank_mold]}·{cat_name}  (cat_id={cat_id})")

    items, total = decode_font.fetch_board_api(gender, rank_mold, cat_id, limit=10, max_pages=max_pages)
    print(f"[*] API 返回 {len(items)} 本 (total_num={total})")

    for it in items:
        it["channel"] = gender
        it["rank_type"] = rank_mold
        it["cat_id"] = str(cat_id)
        it["cat_name"] = cat_name
        it["latest_update"] = normalize.parse_datetime(it.get("latest_update"))
        it["title"] = None
        it["author"] = None
        it["tags"] = None
        it["status"] = None

    if detail_meta:
        # Full metadata via the reliable JSON endpoint (plaintext, not font-encrypted).
        for it in items:
            try:
                info = fetch_detail.fetch_book_info(it["book_id"])
                if info.get("title"):
                    it["title"] = info["title"]
                    it["author"] = info["author"]
                    it["status"] = info["status_text"]
                    if not it["author_id"] and info.get("author_id"):
                        it["author_id"] = info["author_id"]
                    if not it["word_count"] and info.get("word_count"):
                        it["word_count"] = info["word_count"]
            except Exception as e:  # noqa: BLE001
                print(f"    [!] book/info 失败 {it['book_id']}: {e}")
            time.sleep(delay)
    else:
        # Light mode: bootstrap font map from a few book/info calls, then decode.
        pairs = []
        for it in items[: min(8, len(items))]:
            try:
                info = fetch_detail.fetch_book_info(it["book_id"])
                if info.get("title"):
                    pairs.append((it["title_enc"], info["title"]))
                    pairs.append((it["author_enc"], info["author"]))
            except Exception:  # noqa: BLE001
                pass
            time.sleep(delay)
        fmap = decode_font.build_font_map(pairs)
        print(f"[*] 字体映射 bootstrap 完成，映射数={len(fmap)}；解码书名/作者...")
        for it in items:
            it["title"], _ = decode_font.decode(it["title_enc"], fmap)
            it["author"], _ = decode_font.decode(it["author_enc"], fmap)
            if decode_font.needs_decode(it["title"], fmap) or decode_font.needs_decode(
                it["author"], fmap
            ):
                try:
                    info = fetch_detail.fetch_book_info(it["book_id"])
                    if info.get("title"):
                        it["title"] = info["title"]
                        it["author"] = info["author"]
                except Exception:  # noqa: BLE401
                    pass
                time.sleep(delay)

    # store + export
    con = store.init_db(DB_PATH)
    for it in items:
        store.upsert_book(con, it, date.today().isoformat())
        store.insert_snapshot(con, it, date.today().isoformat())
    con.commit()  # 批量写完统一提交（insert_snapshot 已不逐行 commit）
    con.close()

    try:
        jf, cf = store.export_daily(con, items, date.today().isoformat(), SNAP_DIR, board_tag)
        print(f"[+] 完成 {len(items)} 本 -> {os.path.basename(jf)}")
    except OSError as e:
        print(f"    [!] 导出文件失败（数据已入库，可稍后重导）: {e}")
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--light", action="store_true", help="不抓 book/info 全量，仅用 API + 字体映射解出书名/作者（status/tags 为空）")
    ap.add_argument("--board", default=None, help="只跑名称包含该子串的榜单")
    ap.add_argument("--channel", type=int, default=None, help="只跑指定频道：0=女频 1=男频")
    ap.add_argument("--rank-type", type=int, default=None, help="只跑指定榜单类型：1=新书榜 2=阅读榜")
    ap.add_argument("--resume", action="store_true", help="跳过数据库中今日已完成（同 channel/rank_type/cat_id）的榜单")
    ap.add_argument("--max-boards", type=int, default=0, help="最多跑 N 个榜单（0=全部）")
    ap.add_argument("--delay", type=float, default=0.6)
    args = ap.parse_args()

    targets = load_targets()
    if args.channel is not None:
        targets = [t for t in targets if t["gender"] == args.channel]
    if args.rank_type is not None:
        targets = [t for t in targets if t["rank_mold"] == args.rank_type]
    if args.board:
        targets = [t for t in targets if args.board in t["name"]]

    done_keys = set()
    if args.resume:
        con = store.init_db(DB_PATH)
        done_keys = set(
            (r[0], r[1], str(r[2]))
            for r in con.execute(
                "SELECT channel, rank_type, cat_id FROM rank_daily WHERE crawl_date=?",
                (date.today().isoformat(),),
            )
        )
        con.close()

    pending = []
    for t in targets:
        if (t["gender"], t["rank_mold"], str(t["cat_id"])) in done_keys:
            print(f"[=] 跳过已完成: {t['name']}")
            continue
        pending.append(t)
    targets = pending

    if args.max_boards:
        targets = targets[: args.max_boards]

    detail_meta = not args.light
    print(f"[*] 目标榜单数={len(targets)}  模式={'全量(book/info)' if detail_meta else '轻量(字体映射)'}")
    all_rows = []
    for t in targets:
        items = run_one(t, detail_meta=detail_meta, delay=args.delay)
        all_rows.extend(
            {
                "channel": it.get("channel"),
                "rank_type": it.get("rank_type"),
                "cat_id": it.get("cat_id"),
                "cat_name": it.get("cat_name"),
                "rank": it["rank_pos"],
                "book_id": it["book_id"],
                "title": it.get("title"),
                "author": it.get("author"),
                "readers": it["readers"],
                "status": it.get("status") or "",
                "word_count": it.get("word_count") or 0,
                "tags": it.get("tags") or [],
                "latest_chapter": it.get("latest_chapter") or "",
                "latest_update": it["latest_update"].isoformat() if it.get("latest_update") else "",
                "detail_url": it["detail_url"],
            }
            for it in items
        )

    if all_rows:
        jf, cf = store.export_combined(all_rows, date.today().isoformat(), SNAP_DIR)
        print(f"\n[+] 合并导出: {os.path.basename(jf)}  ({len(all_rows)} 行)")

    if targets:
        con = store.init_db(DB_PATH)
        yest = (date.today() - timedelta(days=1)).isoformat()
        t0 = targets[0]
        tr = store.trend(
            con,
            date.today().isoformat(),
            yest,
            channel=t0.get("gender"),
            rank_type=t0.get("rank_mold"),
            cat_id=str(t0.get("cat_id")),
        )
        # C 层：当日书名词频预计算物化进 titles_daily（移出 Web 切日热路径）。
        # 失败不阻断采集——Web 端 getTitles 对未物化日期有 jieba 实时兜底。
        try:
            n = titles_freq_bridge.compute_titles_daily(con, date.today().isoformat())
            con.commit()
            print(f"[+] 词频物化 {n} 条 -> titles_daily")
        except Exception as e:  # noqa: BLE001
            print(f"[!] 词频预计算失败(不影响采集, Web 端将实时兜底): {e}")
        con.close()
        print(trend_summary(tr))


if __name__ == "__main__":
    main()
