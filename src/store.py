"""SQLite storage + daily JSON/CSV export + day-over-day trend comparison."""

import sqlite3
import json
import csv
import os
import re
from datetime import date

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    book_id    TEXT PRIMARY KEY,
    title      TEXT,
    author     TEXT,
    author_id  TEXT,
    tags       TEXT,
    word_count INTEGER,
    status     TEXT,
    first_seen TEXT,
    last_seen  TEXT
);
CREATE TABLE IF NOT EXISTS rank_daily (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    crawl_date  TEXT,
    channel     INTEGER,
    rank_type   INTEGER,
    cat_id      TEXT,
    cat_name    TEXT,
    rank_pos    INTEGER,
    book_id     TEXT,
    title       TEXT,
    author      TEXT,
    author_id   TEXT,
    status      TEXT,
    readers     INTEGER,
    word_count  INTEGER,
    tags        TEXT,
    latest_chapter TEXT,
    latest_update   TEXT,
    detail_url  TEXT,
    UNIQUE(crawl_date, channel, rank_type, cat_id, book_id)
);
CREATE TABLE IF NOT EXISTS titles_daily (
    crawl_date TEXT,
    channel    INTEGER,
    word       TEXT,
    cnt        INTEGER,
    PRIMARY KEY (crawl_date, channel, word)
);
"""

TAGS_PLACEHOLDER = "?"  # kept for readability; tags are stored as JSON text


def derive_is_complete(latest_chapter):
    """从 latest_chapter 文本反推是否完结。

    平台阅读榜的 latest_chapter 常含『终（完结）』『（完）』『大结局』『全书完』等标记，
    可据此把看似缺失的 status 字段找回，用于完结率分析。无标记视为连载中。
    """
    if not latest_chapter:
        return 0
    if re.search(r"(终|完结|大结局|（完）|\(完\)|完）|全书完|完$)", latest_chapter):
        return 1
    return 0


def init_db(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    # timeout/busy_timeout：采集写入时 Web 端（Next.js libsql）同时读同一库，
    # 避免 SQLITE_BUSY 直接失败/挂起导致前端 "Failed to fetch"。
    con = sqlite3.connect(path, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    con.executescript(SCHEMA)
    con.commit()
    return con


def upsert_book(con, item, today):
    con.execute(
        """INSERT INTO books(book_id,title,author,author_id,tags,word_count,status,first_seen,last_seen)
           VALUES(?,?,?,?,?,?,?,?,?)
           ON CONFLICT(book_id) DO UPDATE SET
             title=excluded.title, author=excluded.author, author_id=excluded.author_id,
             tags=excluded.tags, word_count=excluded.word_count, status=excluded.status,
             last_seen=excluded.last_seen""",
        (
            item["book_id"],
            item["title"],
            item["author"],
            item["author_id"],
            json.dumps(item.get("tags") or [], ensure_ascii=False),
            item.get("word_count") or 0,
            item.get("status") or "",
            today,
            today,
        ),
    )


def insert_snapshot(con, item, today):
    con.execute(
        """INSERT OR REPLACE INTO rank_daily(
             crawl_date,channel,rank_type,cat_id,cat_name,rank_pos,book_id,title,author,
             author_id,status,readers,word_count,tags,latest_chapter,latest_update,detail_url)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            today,
            item["channel"],
            item["rank_type"],
            item["cat_id"],
            item["cat_name"],
            item["rank_pos"],
            item["book_id"],
            item["title"],
            item["author"],
            item["author_id"],
            item.get("status") or "",
            item["readers"],
            item.get("word_count") or 0,
            json.dumps(item.get("tags") or [], ensure_ascii=False),
            item.get("latest_chapter") or "",
            item["latest_update"].isoformat() if item.get("latest_update") else "",
            item["detail_url"],
        ),
    )
    # 不在此处逐行 commit：由调用方在批量写完后统一提交，减少 WAL 锁抖动


def export_daily(con, item_list, today, out_dir, board_tag="all"):
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"{today}_{board_tag}_rank")
    rows = []
    for it in item_list:
        rows.append(
            {
                "channel": it.get("channel"),
                "rank_type": it.get("rank_type"),
                "cat_id": it.get("cat_id"),
                "cat_name": it.get("cat_name") or "",
                "rank": it["rank_pos"],
                "book_id": it["book_id"],
                "title": it.get("title"),
                "author": it.get("author"),
                "readers": it["readers"],
                "status": it.get("status") or "",
                "word_count": it.get("word_count") or 0,
                "tags": it.get("tags") or [],
                "latest_chapter": it.get("latest_chapter") or "",
                "latest_update": it["latest_update"].isoformat()
                if it.get("latest_update")
                else "",
                "detail_url": it["detail_url"],
            }
        )
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    with open(base + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "channel",
                "rank_type",
                "cat_id",
                "cat_name",
                "rank",
                "book_id",
                "title",
                "author",
                "readers",
                "status",
                "word_count",
                "tags",
                "latest_chapter",
                "latest_update",
                "detail_url",
            ],
        )
        w.writeheader()
        for r in rows:
            r2 = dict(r)
            r2["tags"] = " ".join(r["tags"]) if isinstance(r["tags"], list) else r["tags"]
            w.writerow(r2)
    return base + ".json", base + ".csv"


def export_combined(all_rows, today, out_dir):
    """Write a single combined JSON/CSV for the whole day across all boards."""
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"{today}_all_rank")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(all_rows, f, ensure_ascii=False, indent=2)
    with open(base + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "channel",
                "rank_type",
                "cat_id",
                "cat_name",
                "rank",
                "book_id",
                "title",
                "author",
                "readers",
                "status",
                "word_count",
                "tags",
                "latest_chapter",
                "latest_update",
                "detail_url",
            ],
        )
        w.writeheader()
        for r in all_rows:
            r2 = dict(r)
            r2["tags"] = " ".join(r["tags"]) if isinstance(r["tags"], list) else r["tags"]
            w.writerow(r2)
    return base + ".json", base + ".csv"


def trend(con, today, yesterday, channel=None, rank_type=None, cat_id=None):
    """Compare today's snapshot with yesterday's: rank movement + readers delta.

    Optionally restrict to one board (channel/rank_type/cat_id).
    """
    sql = (
        "SELECT a.book_id, a.title, a.rank_pos, b.rank_pos, a.readers, b.readers "
        "FROM rank_daily a "
        "LEFT JOIN rank_daily b ON a.book_id=b.book_id AND b.crawl_date=? "
        "WHERE a.crawl_date=?"
    )
    params = [yesterday, today]
    if channel is not None:
        sql += " AND a.channel=?"
        params.append(channel)
    if rank_type is not None:
        sql += " AND a.rank_type=?"
        params.append(rank_type)
    if cat_id is not None:
        sql += " AND a.cat_id=?"
        params.append(cat_id)
    sql += " ORDER BY a.rank_pos"
    cur = con.execute(sql, params)
    out = []
    for bid, title, r_today, r_yest, rd_today, rd_yest in cur.fetchall():
        out.append(
            {
                "book_id": bid,
                "title": title,
                "rank_today": r_today,
                "rank_yesterday": r_yest,
                "rank_delta": (r_yest - r_today) if r_yest else None,
                "readers_today": rd_today,
                "readers_yesterday": rd_yest,
                "readers_delta": (rd_today - rd_yest) if rd_yest is not None else None,
            }
        )
    return out


def upsert_titles_daily(con, rows):
    """幂等写入 (crawl_date, channel, word, cnt) 词频物化数据。

    供 C 层（titles 词频预计算）使用：采集/回填时用 node-rs 分词结果落盘，
    使 Web 端 getTitles 切日时直接读表、不再实时跑 jieba。
    rows: list of (crawl_date, channel, word, cnt)
    """
    con.executemany(
        "INSERT OR REPLACE INTO titles_daily(crawl_date, channel, word, cnt) VALUES(?,?,?,?)",
        rows,
    )
