#!/usr/bin/env python3
"""将本地 fanqie_rank.db 的 rank_daily 同步到 Turso (libSQL)。

部署到 Vercel 等公网环境时，网站只读 Turso；本地采集（WorkBuddy 自动化 / 任务计划）
跑完 pipeline.py 后，执行本脚本把快照推送到云端。

用法：
    pip install libsql-client
    TURSO_URL=libsql://xxxx.turso.io TURSO_AUTH_TOKEN=xxx \
        python scripts/sync_to_turso.py
可选：
    TURSO_CLEAR=1  先清空远端 rank_daily 再全量写入（用于重置）
"""
import sqlite3
import os
import sys
import asyncio

try:
    from libsql_client import create_client
except ImportError:
    sys.exit("请先安装依赖: pip install libsql-client")

LOCAL_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fanqie_rank.db")

COLUMNS = [
    "crawl_date", "channel", "rank_type", "cat_id", "cat_name", "rank_pos",
    "book_id", "title", "author", "author_id", "status", "readers",
    "word_count", "tags", "latest_chapter", "latest_update", "detail_url",
]

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS rank_daily (
    crawl_date    TEXT,
    channel       INTEGER,
    rank_type     INTEGER,
    cat_id        INTEGER,
    cat_name      TEXT,
    rank_pos      INTEGER,
    book_id       TEXT,
    title         TEXT,
    author        TEXT,
    author_id     TEXT,
    status        TEXT,
    readers       INTEGER,
    word_count    INTEGER,
    tags          TEXT,
    latest_chapter TEXT,
    latest_update TEXT,
    detail_url    TEXT,
    PRIMARY KEY (crawl_date, channel, rank_type, cat_id, book_id)
)
"""

SUB_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS subscriptions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,
    target     TEXT NOT NULL,
    note       TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""
SUB_INDEX_SQL = "CREATE INDEX IF NOT EXISTS idx_sub_kind_target ON subscriptions(kind, target)"


def _to(val):
    return None if val is None else val


async def main():
    url = os.environ.get("TURSO_URL")
    token = os.environ.get("TURSO_AUTH_TOKEN")
    if not url or not token:
        sys.exit("缺少环境变量 TURSO_URL / TURSO_AUTH_TOKEN")
    if not os.path.exists(LOCAL_DB):
        sys.exit(f"找不到本地库: {LOCAL_DB}")

    src = sqlite3.connect(LOCAL_DB)
    src.row_factory = sqlite3.Row
    rows = src.execute(f"SELECT {', '.join(COLUMNS)} FROM rank_daily").fetchall()
    src.close()

    client = create_client(url=url, auth_token=token)
    await client.execute(CREATE_SQL)
    await client.execute(SUB_CREATE_SQL)
    await client.execute(SUB_INDEX_SQL)
    if os.environ.get("TURSO_CLEAR") == "1":
        await client.execute("DELETE FROM rank_daily")

    col = ", ".join(COLUMNS)
    ph = ", ".join(["?"] * len(COLUMNS))
    n = 0
    for r in rows:
        vals = tuple(_to(r[c]) for c in COLUMNS)
        await client.execute(
            f"INSERT OR REPLACE INTO rank_daily ({col}) VALUES ({ph})", vals
        )
        n += 1
    await client.close()
    print(f"已同步 {n} 行到 Turso ({url})")


if __name__ == "__main__":
    asyncio.run(main())
