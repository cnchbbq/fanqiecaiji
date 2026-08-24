import { Client } from "@libsql/client";
import { latestDate, allDates, ensureSubSchema } from "./db";
import { withCache, DEFAULT_TTL_MS } from "./cache";

export const CH = ["女频", "男频"];

// 从 latest_chapter 反推完结状态（与 src/store.py derive_is_complete 一致）
const RE_COMPLETE =
  /(终|完|结)\s*[（(]?\s*(完|结|更)?\s*[）)]?|全文完|已完结|完本|完结/i;

export function deriveIsComplete(latestChapter?: string | null): boolean {
  if (!latestChapter) return false;
  return RE_COMPLETE.test(latestChapter);
}

function median(arr: number[]): number {
  if (!arr.length) return 0;
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2);
}

/* ---------------- KPI ---------------- */
export interface Kpi {
  date: string;
  totalReaders: number;
  boards: number;
  books: number;
}
export async function getKpi(db: Client, date?: string): Promise<Kpi> {
  const d = date ?? (await latestDate(db));
  return withCache(`kpi:${d}`, DEFAULT_TTL_MS, async () => {
    const r = await db.execute({
      sql: `SELECT
        SUM(readers) AS tr,
        COUNT(*) AS books,
        COUNT(DISTINCT channel||'-'||rank_type||'-'||cat_id) AS boards
        FROM rank_daily WHERE crawl_date=?`,
      args: [d],
    });
    const row: any = r.rows[0] || {};
    return {
      date: d,
      totalReaders: Number(row.tr) || 0,
      books: Number(row.books) || 0,
      boards: Number(row.boards) || 0,
    };
  });
}

/* ---------------- 赛道机会矩阵 ---------------- */
export interface OppPoint {
  cat: string;
  ch: number;
  comp: number;
  opp: number;
  tot: number;
  ratio: number;
}
export type Quadrant = "蓝海" | "红海" | "热门" | "冷门";
export interface Opportunity {
  points: OppPoint[];
  oppTop: OppPoint[];
  oppTopFemale: OppPoint[];
  oppTopMale: OppPoint[];
  medComp: number;
  medRatio: number;
}
/** 按「竞争烈度(comp) × 读者倍数(ratio)」划分四象限，与矩阵、Top10 列表口径一致 */
export function classifyQuadrant(
  p: OppPoint,
  medComp: number,
  medRatio: number
): Quadrant {
  const lowComp = p.comp < medComp;
  const highRatio = p.ratio > medRatio;
  if (lowComp && highRatio) return "蓝海";
  if (!lowComp && !highRatio) return "红海";
  if (!lowComp && highRatio) return "热门";
  return "冷门";
}
export async function getOpportunity(db: Client, date?: string): Promise<Opportunity> {
  const d = date ?? (await latestDate(db));
  return withCache(`opp:${d}`, DEFAULT_TTL_MS, async () => {
    // A1 优化：原实现为「取 DISTINCT 类目 → 每个类目串行 2 条 AVG」的 N+1（37 类目共 74 条）。
    // 折叠为 2 条 GROUP BY 聚合，结果与原逻辑逐字段一致：
    //   comp = 新书榜(rank_type=1) 篇均在读；opp = 阅读榜(rank_type=2) 篇均；tot = 阅读榜总在读。
    const compR = await db.execute({
      sql: `SELECT cat_name, channel, AVG(readers) a
            FROM rank_daily WHERE crawl_date=? AND rank_type=1
            GROUP BY cat_name, channel`,
      args: [d],
    });
    const compMap = new Map<string, number>();
    for (const r of compR.rows) {
      compMap.set(`${r.cat_name}|${r.channel}`, Math.round(Number((r as any).a) || 0));
    }
    const oppR = await db.execute({
      sql: `SELECT cat_name, channel, AVG(readers) a, SUM(readers) s
            FROM rank_daily WHERE crawl_date=? AND rank_type=2
            GROUP BY cat_name, channel`,
      args: [d],
    });
    const points: OppPoint[] = [];
    for (const r of oppR.rows) {
      const cat = r.cat_name as string;
      const ch = Number(r.channel);
      const comp = compMap.get(`${cat}|${ch}`) || 0; // 该赛道新书端篇均（无新书端则为 0）
      const opp = Math.round(Number((r as any).a) || 0);
      const tot = Number((r as any).s) || 0;
      // 读者倍数 = 阅读榜篇均 ÷ 新书榜篇均；倍越高越蓝海（阅读端需求远大于新书端竞争）
      const ratio = comp > 0 ? Math.round((opp / comp) * 100) / 100 : 0;
      if (comp > 0) points.push({ cat, ch, comp, opp, tot, ratio });
    }
    // 顺序仅影响底图渲染（散点不依赖顺序），但排序后便于 QA diff 确定性比对
    points.sort((x, y) => (x.cat === y.cat ? x.ch - y.ch : x.cat < y.cat ? -1 : 1));
    const medComp = median(points.map((p) => p.comp));
    // 读者倍数中位数：作为纵坐标「蓝海度」的中位线，使四象限划分与 Top10 口径一致
    const medRatio = median(points.map((p) => p.ratio));
    // 仅取真正落入「蓝海」象限（低竞争·高读者倍数）的赛道进入推荐榜，
    // 与矩阵配色/读图指南严格一致，避免「矩阵里是冷门、列表里却标蓝海」的矛盾。
    const isBlue = (p: OppPoint) => classifyQuadrant(p, medComp, medRatio) === "蓝海";
    const oppTop = [...points]
      .filter(isBlue)
      .sort((a, b) => b.ratio - a.ratio)
      .slice(0, 10);
    // 按频道各自取蓝海 Top10（女频 ch=0 / 男频 ch=1），供首页分栏展示
    const oppTopFemale = points
      .filter((p) => p.ch === 0 && isBlue(p))
      .sort((a, b) => b.ratio - a.ratio)
      .slice(0, 10);
    const oppTopMale = points
      .filter((p) => p.ch === 1 && isBlue(p))
      .sort((a, b) => b.ratio - a.ratio)
      .slice(0, 10);
    return { points, oppTop, oppTopFemale, oppTopMale, medComp, medRatio };
  });
}

/* ---------------- 跨日趋势动量（按榜单分类细化） ---------------- */
export interface TrendBook {
  book_id: string;
  title: string;
  cat: string;
  ch: number; // 0=女频 1=男频
  delta: number; // 新书榜在读增量（cur - prev；新上榜则为 cur）
  cur: number; // 当前在读
  prev: number; // 前一日在读
  prevRank: number | null; // 前一日排名（新上榜为 null）
  curRank: number; // 当前排名
}
export interface TrendTrack {
  channel: number;
  cat: string;
  delta: number; // 赛道动量 = 该分类新书榜在读总增量
  books: number; // 该赛道当日上榜书本数
  topBooks: TrendBook[]; // 对标黑马 Top3（按 delta 降序）
}
export interface TrendData {
  tracks: TrendTrack[]; // 全部赛道，按 delta 降序
  horsesByCat: Record<string, TrendBook[]>; // "ch|cat" -> 对标黑马（按 delta 降序）
  allHorses: TrendBook[]; // 全站黑马 Top10
}
export interface Trend {
  available: boolean;
  dates?: string[];
  note?: string;
  cur?: string; // 当前对比日（快照日）
  prev?: string; // 前一日（动量 = cur - prev）
  boards: { [k: number]: TrendData }; // 1=新书榜 2=阅读榜，前端切换对照
}
export async function getTrend(db: Client, curDate?: string): Promise<Trend> {
  const dates = await allDates(db);
  const cur = curDate && dates.includes(curDate) ? curDate : dates[dates.length - 1];
  const idx = dates.indexOf(cur);
  const prev = idx > 0 ? dates[idx - 1] : null;
  if (!prev) {
    return {
      available: false,
      dates,
      cur,
      note: "该日为最早快照，无前一日可对比跨日动量。",
      boards: {},
    };
  }
  // 仅缓存「重计算部分」（两整日快照拉取 + 内存聚合），dates 始终实时取，避免日历陈旧。
  const cached = await withCache(`trend:${cur}`, DEFAULT_TTL_MS, async () => {
    const prevR = await db.execute({
      sql: `SELECT book_id, readers, rank_pos, rank_type FROM rank_daily WHERE crawl_date=?`,
      args: [prev],
    });
    const curR = await db.execute({
      sql: `SELECT book_id, title, channel, rank_type, cat_name, readers, rank_pos FROM rank_daily WHERE crawl_date=?`,
      args: [cur],
    });
    // 同时计算「新书榜(rank_type=1)」与「阅读榜(rank_type=2)」两套跨日动量，
    // 前端用切换开关对照两种视角：新书榜=近期上架书涨势（黑马信号更纯粹、更适合作者对标）；
    // 阅读榜=存量累计在读（被头部大书拉动，反映整体热度）。
    const boards: { [k: number]: TrendData } = {};
    for (const rt of [1, 2]) {
      boards[rt] = computeTrendFor(prevR.rows, curR.rows, rt);
    }
    return { boards, prev };
  });
  return { available: true, dates, cur, prev: cached.prev, boards: cached.boards };
}

/** 按指定 rank_type 计算一套跨日趋势动量数据（赛道动量 + 各分类对标黑马） */
function computeTrendFor(
  prevRows: any[],
  curRows: any[],
  rankType: number
): TrendData {
  // 前一日取数按 rank_type 隔离，避免与另一榜单串列
  const prevMap = new Map<string, any>();
  for (const r of prevRows) {
    if (Number(r.rank_type) !== rankType) continue;
    prevMap.set(r.book_id as string, r);
  }
  const horsesByCat = new Map<string, TrendBook[]>();
  const trackSum = new Map<string, number>();
  const trackCount = new Map<string, number>();
  const allHorses: TrendBook[] = [];
  for (const r of curRows) {
    if (Number(r.rank_type) !== rankType) continue;
    const p = prevMap.get(r.book_id as string);
    const ch = Number(r.channel);
    const cat = r.cat_name as string;
    const curR2 = Number(r.readers);
    const prevR2 = p ? Number(p.readers) : 0;
    const delta = p ? curR2 - prevR2 : curR2;
    const book: TrendBook = {
      book_id: r.book_id as string,
      title: r.title as string,
      cat,
      ch,
      delta,
      cur: curR2,
      prev: prevR2,
      prevRank: p ? Number(p.rank_pos) : null,
      curRank: Number(r.rank_pos),
    };
    const key = `${ch}|${cat}`;
    if (!horsesByCat.has(key)) horsesByCat.set(key, []);
    horsesByCat.get(key)!.push(book);
    trackSum.set(key, (trackSum.get(key) || 0) + delta);
    trackCount.set(key, (trackCount.get(key) || 0) + 1);
    allHorses.push(book);
  }
  // 每分类内黑马按 delta 降序
  for (const list of horsesByCat.values()) list.sort((a, b) => b.delta - a.delta);
  // 赛道动量榜
  const tracks: TrendTrack[] = [];
  for (const [key, sum] of trackSum) {
    const [chS, cat] = key.split("|");
    const ch = Number(chS);
    const list = horsesByCat.get(key) || [];
    tracks.push({
      channel: ch,
      cat,
      delta: sum,
      books: trackCount.get(key) || 0,
      topBooks: list.slice(0, 3),
    });
  }
  tracks.sort((a, b) => b.delta - a.delta);
  allHorses.sort((a, b) => b.delta - a.delta);
  // 转成可序列化对象
  const horsesObj: Record<string, TrendBook[]> = {};
  for (const [k, v] of horsesByCat) horsesObj[k] = v;
  return {
    tracks,
    horsesByCat: horsesObj,
    allHorses: allHorses.slice(0, 10),
  };
}

/* ---------------- 书籍搜索 / 榜单浏览器 ---------------- */
export interface BookRow {
  crawl_date: string;
  book_id: string;
  channel: number;
  rank_type: number;
  cat_name: string;
  rank_pos: number;
  title: string;
  author: string;
  readers: number;
  word_count: number;
  isComplete: boolean;
  detail_url: string;
}
export interface BooksResult {
  rows: BookRow[];
  total: number;
  page: number;
  pageSize: number;
}
export async function searchBooks(
  db: Client,
  opts: {
    q?: string;
    channel?: number;
    rankType?: number;
    cat?: string;
  sort?: string;
  order?: "asc" | "desc";
  page?: number;
  pageSize?: number;
  date?: string; // 指定快照日（默认最新）
}
): Promise<BooksResult> {
  const date = opts.date ?? (await latestDate(db));
  const where: string[] = ["crawl_date=?"]; // 默认只看最新一日
  const args: any[] = [date];
  if (opts.q) {
    where.push("(title LIKE ? OR author LIKE ?)");
    args.push(`%${opts.q}%`, `%${opts.q}%`);
  }
  if (opts.channel !== undefined && opts.channel !== null) {
    where.push("channel=?");
    args.push(opts.channel);
  }
  if (opts.rankType !== undefined && opts.rankType !== null) {
    where.push("rank_type=?");
    args.push(opts.rankType);
  }
  if (opts.cat) {
    where.push("cat_name=?");
    args.push(opts.cat);
  }
  const w = where.join(" AND ");
  const countR = await db.execute({
    sql: `SELECT COUNT(*) AS n FROM rank_daily WHERE ${w}`,
    args,
  });
  const total = Number((countR.rows[0] as any).n) || 0;
  const page = opts.page ?? 1;
  const pageSize = opts.pageSize ?? 50;
  const allowed = new Set(["readers", "word_count", "rank_pos", "title", "cat_name"]);
  const sort = allowed.has(opts.sort || "") ? opts.sort! : "rank_pos";
  const order = opts.order === "asc" ? "ASC" : "DESC";
  const off = (page - 1) * pageSize;
  const r = await db.execute({
    sql: `SELECT crawl_date, book_id, channel, rank_type, cat_name, rank_pos, title, author, readers, word_count, latest_chapter, detail_url
          FROM rank_daily WHERE ${w} ORDER BY ${sort} ${order} LIMIT ? OFFSET ?`,
    args: [...args, pageSize, off],
  });
  const rows: BookRow[] = r.rows.map((x: any) => ({
    crawl_date: x.crawl_date,
    book_id: x.book_id,
    channel: Number(x.channel),
    rank_type: Number(x.rank_type),
    cat_name: x.cat_name,
    rank_pos: Number(x.rank_pos),
    title: x.title,
    author: x.author,
    readers: Number(x.readers),
    word_count: Number(x.word_count),
    isComplete: deriveIsComplete(x.latest_chapter),
    detail_url: x.detail_url,
  }));
  return { rows, total, page, pageSize };
}

export async function allCats(db: Client): Promise<string[]> {
  const r = await db.execute(
    `SELECT DISTINCT cat_name FROM rank_daily ORDER BY cat_name`
  );
  return r.rows.map((x) => x.cat_name as string);
}

/* ---------------- 单书详情 + 排名轨迹 ---------------- */
export interface BookAppearance {
  crawl_date: string;
  channel: number;
  rank_type: number;
  cat_name: string;
  rank_pos: number;
  readers: number;
  word_count: number;
  isComplete: boolean;
}
export interface BookDetail {
  bookId: string;
  title: string;
  author: string;
  isComplete: boolean;
  appearances: BookAppearance[]; // 所有日期 × 所有榜单，按 crawl_date desc, rank_pos asc
}
export async function getBook(
  db: Client,
  bookId: string
): Promise<BookDetail | null> {
  const r = await db.execute({
    sql: `SELECT crawl_date, channel, rank_type, cat_name, rank_pos, title, author, readers, word_count, latest_chapter
          FROM rank_daily WHERE book_id=? ORDER BY crawl_date DESC, rank_pos ASC`,
    args: [bookId],
  });
  if (!r.rows.length) return null;
  const rows = r.rows as any[];
  const title = (rows[0].title as string) || "";
  const author = (rows[0].author as string) || "";
  const isComplete = deriveIsComplete(rows[0].latest_chapter);
  const appearances: BookAppearance[] = rows.map((x) => ({
    crawl_date: x.crawl_date,
    channel: Number(x.channel),
    rank_type: Number(x.rank_type),
    cat_name: x.cat_name,
    rank_pos: Number(x.rank_pos),
    readers: Number(x.readers),
    word_count: Number(x.word_count),
    isComplete: deriveIsComplete(x.latest_chapter),
  }));
  return { bookId, title, author, isComplete, appearances };
}

export interface BookTrendPoint {
  date: string;
  bestRank: number; // 当日最好排名（最小 rank_pos）
  maxReaders: number; // 当日最大在读
  boards: number; // 当日出现榜单数
}
export interface BookTrend {
  points: BookTrendPoint[];
  multi: boolean; // 是否多日（可画趋势线）
}
export async function getBookTrend(
  db: Client,
  bookId: string
): Promise<BookTrend> {
  const r = await db.execute({
    sql: `SELECT crawl_date,
            MIN(rank_pos) AS best,
            MAX(readers) AS mr,
            COUNT(*) AS boards
          FROM rank_daily WHERE book_id=? GROUP BY crawl_date ORDER BY crawl_date`,
    args: [bookId],
  });
  const points: BookTrendPoint[] = (r.rows as any[]).map((x) => ({
    date: x.crawl_date,
    bestRank: Number(x.best),
    maxReaders: Number(x.mr),
    boards: Number(x.boards),
  }));
  return { points, multi: points.length > 1 };
}

/* ---------------- 赛道 / 单书 订阅 + 每日变化 ---------------- */
export interface Subscription {
  id: number;
  kind: "track" | "book";
  target: string;
  note: string;
  created_at: string;
}
export async function listSubscriptions(db: Client): Promise<Subscription[]> {
  await ensureSubSchema(db);
  const r = await db.execute({
    sql: `SELECT id, kind, target, note, created_at FROM subscriptions ORDER BY created_at DESC, id DESC`,
    args: [],
  });
  return (r.rows as any[]).map((x) => ({
    id: Number(x.id),
    kind: x.kind,
    target: x.target,
    note: x.note || "",
    created_at: x.created_at,
  }));
}
export async function addSubscription(
  db: Client,
  kind: "track" | "book",
  target: string,
  note: string
): Promise<Subscription> {
  await ensureSubSchema(db);
  const r = await db.execute({
    sql: `INSERT INTO subscriptions (kind, target, note) VALUES (?, ?, ?)
          RETURNING id, kind, target, note, created_at`,
    args: [kind, target, note],
  });
  const x = (r.rows as any[])[0];
  return {
    id: Number(x.id),
    kind: x.kind,
    target: x.target,
    note: x.note || "",
    created_at: x.created_at,
  };
}
export async function removeSubscription(db: Client, id: number): Promise<void> {
  await ensureSubSchema(db);
  await db.execute({ sql: `DELETE FROM subscriptions WHERE id=?`, args: [id] });
}

/** 对单条订阅，计算其相对上一日的今日变化。复用 getTrend 思路。 */
export interface SubChange {
  kind: string;
  target: string;
  note: string;
  deltaReaders: number; // 在读增量（汇总该 target 下所有书）
  risingBooks: number; // 排名上升的书数
  topMover?: { title: string; delta: number; cur: number };
}
export async function computeSubscriptionChanges(
  db: Client,
  sub: Subscription
): Promise<SubChange> {
  const dates = await allDates(db);
  const base: SubChange = {
    kind: sub.kind,
    target: sub.target,
    note: sub.note,
    deltaReaders: 0,
    risingBooks: 0,
  };
  if (dates.length < 2) return base;
  const prev = dates[dates.length - 2];
  const cur = dates[dates.length - 1];
  let prevSql: string;
  let curSql: string;
  const args: any[] = [];
  if (sub.kind === "book") {
    prevSql = `SELECT book_id, title, readers, rank_pos FROM rank_daily WHERE crawl_date=? AND book_id=?`;
    curSql = prevSql;
    args.push(sub.target);
  } else {
    prevSql = `SELECT book_id, title, cat_name, readers, rank_pos FROM rank_daily WHERE crawl_date=? AND cat_name=?`;
    curSql = prevSql;
    args.push(sub.target);
  }
  const prevR = await db.execute({
    sql: prevSql,
    args: [prev, ...args],
  });
  const prevMap = new Map<string, any>();
  for (const r of prevR.rows) prevMap.set(r.book_id as string, r);
  const curR = await db.execute({ sql: curSql, args: [cur, ...args] });
  let topMover: { title: string; delta: number; cur: number } | undefined;
  for (const r of curR.rows) {
    const p = prevMap.get(r.book_id as string);
    const delta = p
      ? Number(r.readers) - Number(p.readers)
      : Number(r.readers);
    base.deltaReaders += delta;
    if (p && Number(r.rank_pos) < Number(p.rank_pos)) base.risingBooks++;
    if (!topMover || delta > topMover.delta)
      topMover = { title: r.title as string, delta, cur: Number(r.readers) };
  }
  base.topMover = topMover;
  return base;
}
