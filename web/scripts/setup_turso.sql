-- 在 Turso 控制台 (https://turso.tech) 或 `turso db shell <db>` 执行本文件，
-- 一次性建好网站所需的所有表与索引。sync_to_turso.py 也会在同步时幂等建表。
-- rank_daily: 每日榜单快照（主键保证按 日期+频道+榜单类型+分类+书 幂等写入）
CREATE TABLE IF NOT EXISTS rank_daily (
    crawl_date     TEXT,
    channel        INTEGER,
    rank_type      INTEGER,
    cat_id         INTEGER,
    cat_name       TEXT,
    rank_pos       INTEGER,
    book_id        TEXT,
    title          TEXT,
    author         TEXT,
    author_id      TEXT,
    status         TEXT,
    readers        INTEGER,
    word_count     INTEGER,
    tags           TEXT,
    latest_chapter TEXT,
    latest_update  TEXT,
    detail_url     TEXT,
    PRIMARY KEY (crawl_date, channel, rank_type, cat_id, book_id)
);
CREATE INDEX IF NOT EXISTS idx_rd_date ON rank_daily(crawl_date);
CREATE INDEX IF NOT EXISTS idx_rd_book ON rank_daily(book_id);
CREATE INDEX IF NOT EXISTS idx_rd_cat  ON rank_daily(cat_name);

-- subscriptions: 用户侧订阅（网站读写，本地/云端均适用）
CREATE TABLE IF NOT EXISTS subscriptions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,   -- 'track' = 赛道(cat_name) | 'book' = 单书(book_id)
    target     TEXT NOT NULL,
    note       TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_sub_kind_target ON subscriptions(kind, target);
