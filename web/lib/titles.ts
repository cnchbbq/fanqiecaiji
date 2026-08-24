import "server-only";
import { Client } from "@libsql/client";
import { Jieba } from "@node-rs/jieba";
import { dict } from "@node-rs/jieba/dict";
import { latestDate } from "./db";
import { withCache, DEFAULT_TTL_MS } from "./cache";

export interface TitleItem {
  word: string;
  count: number;
}
export interface Titles {
  female: TitleItem[];
  male: TitleItem[];
}

// —— 真实中文分词（jieba）+ 网文标题领域词表 ——
// 旧实现用「相邻 2 字滑动窗口」统计，会把书名里的「：」「，」副标题分隔符
// 切成「后，」「穿：」「墓：」「：开」等无意义碎片混入高频词；且不是真正的「词汇」。
// 改为 jieba 分词取真实词，并用 user dict 保住 快穿/穿成/赘婿/战神 等网文专属 2 字词。
const USER_DICT = [
  "快穿","穿书","穿成","重生","求生","末世","盗墓","系统","女配","男主",
  "恶毒","开局","无敌","修仙","赘婿","战神","种田","团宠","反派","签到",
  "神豪","医妃","农门","王妃","皇后","将军","嫡女","全能","最强","全民",
  "直播","穿越","游戏","玄幻","都市","灵气","复苏","神医","弃少","甜宠",
  "总裁","豪门","闪婚","病娇","奶爸","奶妈","龙傲天","女强","男强","双强",
  "萌宝","小說","废柴","逆袭","炮灰","替身","白月光","黑莲花","读心术",
  "无限流","基建","苟住","摆烂","躺平","打工","摆摊","鉴宝","风水","医品",
  "农女","旺夫","锦鲤","万人迷","攻略","绑定","宿主","金手指","外挂","满级",
].map((w) => `${w} 1000 n`).join("\n");

let _jieba: Jieba | null = null;
function getJieba(): Jieba {
  if (!_jieba) {
    const buf = Buffer.concat([Buffer.from(dict as unknown as Uint8Array), Buffer.from(USER_DICT, "utf-8")]);
    _jieba = Jieba.withDict(new Uint8Array(buf));
  }
  return _jieba;
}

// 仅保留「中文词」：长度≥2 且全为中日韩表意文字；过滤单字、标点、数字、英文。
const CJK = /[㐀-鿿]/;
const STOP2 = new Set([
  "我们","你们","他们","什么","怎么","一个","自己","可以","已经","因为",
  "所以","这个","那个","不是","就是","还是","这么","那么","一样","时候",
  "没有","一些","这些","那些","起来","出来","过来","里面","的话","成为",
  "对于","以及","并且","进行","通过","由于","因此","一座",
]);

// 按天缓存（多日期、带 TTL），避免切不同历史快照时反复对全量书名重算分词。
// 原先的单条目 _titlesCache 仅缓存「上一次请求的日期」，已替换为 lib/cache 的 withCache。

export async function getTitles(db: Client, date?: string): Promise<Titles> {
  const d = date ?? (await latestDate(db));
  return withCache(`titles:${d}`, DEFAULT_TTL_MS, async () => {
    // C 层：优先读 titles_daily 物化表（采集/回填时已用 node-rs 预计算，热路径零 jieba）。
    const exists = await db.execute({
      sql: `SELECT COUNT(*) AS n FROM titles_daily WHERE crawl_date=?`,
      args: [d],
    });
    const n = Number((exists.rows[0] as any).n) || 0;
    if (n > 0) {
      const f = await db.execute({
        sql: `SELECT word, cnt FROM titles_daily WHERE crawl_date=? AND channel=0 ORDER BY cnt DESC, word ASC LIMIT 20`,
        args: [d],
      });
      const m = await db.execute({
        sql: `SELECT word, cnt FROM titles_daily WHERE crawl_date=? AND channel=1 ORDER BY cnt DESC, word ASC LIMIT 20`,
        args: [d],
      });
      const toItems = (rows: any[]): TitleItem[] =>
        rows.map((r) => ({ word: r.word as string, count: Number(r.cnt) || 0 }));
      return { female: toItems(f.rows), male: toItems(m.rows) };
    }

    // 兜底：该日尚未物化（新采集/未回填）→ 实时 jieba，保证不白屏。
    console.warn(`[titles] ${d} 未物化 titles_daily，回退 jieba 实时计算`);
    const res = await db.execute({
      sql: `SELECT title, channel FROM rank_daily WHERE crawl_date=? AND title IS NOT NULL AND title!=''`,
      args: [d],
    });
    const female = new Map<string, number>();
    const male = new Map<string, number>();
    const jieba = getJieba();
    for (const r of res.rows) {
      const t = (r.title as string) || "";
      const ch = Number(r.channel);
      const m = ch === 0 ? female : male;
      const toks = jieba.cut(t);
      for (const w of toks) {
        if (w.length < 2) continue; // 丢弃单字（我/成/后/从…）
        if (![...w].every((c) => CJK.test(c))) continue; // 丢弃含标点/数字/英文的碎片
        if (STOP2.has(w)) continue;
        m.set(w, (m.get(w) || 0) + 1);
      }
    }
    const top = (m: Map<string, number>) =>
      [...m.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 20)
        .map(([word, count]) => ({ word, count }));
    return { female: top(female), male: top(male) };
  });
}
