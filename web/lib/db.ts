import { createClient, type Client } from "@libsql/client";

let _client: Client | null = null;

/**
 * 连接优先级：
 *   1. 环境变量 DATABASE_URL + TURSO_AUTH_TOKEN  →  Turso 云 SQLite（公网部署）
 *   2. 本地文件 file:../fanqie_rank.db            →  本机 / 未配置 Turso 时
 */
export function getDb(): Client {
  if (_client) return _client;
  const url = process.env.DATABASE_URL || "file:../fanqie_rank.db";
  const authToken = process.env.TURSO_AUTH_TOKEN;
  _client = authToken
    ? createClient({ url, authToken })
    : createClient({ url });
  // 本地 file: 模式下，采集端（Python）写入时读请求可能撞上写锁；
  // 设置 busy_timeout 让查询等待锁释放而不是立即失败/挂起，避免前端 "Failed to fetch"。
  if (!authToken) {
    _client.execute("PRAGMA busy_timeout = 10000").catch(() => {});
  }
  return _client;
}

export async function latestDate(db: Client): Promise<string> {
  const r = await db.execute("SELECT MAX(crawl_date) AS d FROM rank_daily");
  return (r.rows[0]?.d as string) ?? "";
}

export async function allDates(db: Client): Promise<string[]> {
  const r = await db.execute(
    "SELECT DISTINCT crawl_date AS d FROM rank_daily ORDER BY d"
  );
  return r.rows.map((x) => x.d as string);
}

/** 订阅表（用户侧数据，由网站读写；本地 SQLite / Turso 均适用）。幂等建表。 */
export const SUB_SCHEMA = `
CREATE TABLE IF NOT EXISTS subscriptions (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  kind     TEXT NOT NULL,        -- 'track' = 赛道(cat_name) | 'book' = 单书(book_id)
  target   TEXT NOT NULL,        -- cat_name 或 book_id
  note     TEXT,                 -- 展示名（如分类中文名 / 书名）
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_sub_kind_target ON subscriptions(kind, target);
`;

export async function ensureSubSchema(db: Client): Promise<void> {
  await db.execute(SUB_SCHEMA);
}
