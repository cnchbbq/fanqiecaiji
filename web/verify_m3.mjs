// M3 正确性验证：对比「titles_daily 物化读表」 vs 「node-rs 实时分词(原 getTitles 逻辑)」。
//
// 二者共用同一 @node-rs/jieba + 同一 USER_DICT/STOP2/CJK 规则，理应逐字段一致。
// 验证项（用户 QA 关注错误/遗漏/重复）：
//   - 每频道 Top-20 的 (词 -> 次数) 映射完全一致（无遗漏、无重复、次数一致）
//   - 长度一致（不会多/少词）
// 并列词频的榜内先后（ORDER BY cnt DESC, word ASC vs 首次遇到序）仅作提示，不作为 FAIL 判据。
//
// 用法： node verify_m3.mjs [日期...]   缺省=对比 titles_daily 已物化的所有日期

import { createClient } from "@libsql/client";
import { computeTitlesFreq } from "./lib/titles_freq_node.mjs";

const db = createClient({ url: "file:../fanqie_rank.db" });

async function materialized(date, channel) {
  const r = await db.execute({
    sql: "SELECT word, cnt FROM titles_daily WHERE crawl_date=? AND channel=? ORDER BY cnt DESC, word ASC",
    args: [date, channel],
  });
  return r.rows.map((x) => ({ word: x.word, count: Number(x.cnt) }));
}

async function liveFreq(date) {
  const r = await db.execute({
    sql: "SELECT title, channel FROM rank_daily WHERE crawl_date=? AND title IS NOT NULL AND title!=''",
    args: [date],
  });
  const rows = r.rows.map((x) => [x.title, Number(x.channel)]);
  return computeTitlesFreq(rows);
}

const toMap = (list) => new Map(list.map((x) => [x.word, x.count]));
const sameMap = (a, b) => {
  if (a.size !== b.size) return false;
  for (const [k, v] of a) if (b.get(k) !== v) return false;
  return true;
};

function compare(name, live, mat) {
  const lm = toMap(live);
  const mm = toMap(mat);
  const mapOk = sameMap(lm, mm);
  const lenOk = live.length === mat.length;
  const words = [];
  if (!mapOk) {
    for (const w of lm.keys()) if (!mm.has(w)) words.push("+" + w);
    for (const w of mm.keys()) if (!lm.has(w)) words.push("-" + w);
    for (const [w, c] of lm) if (mm.has(w) && mm.get(w) !== c) words.push(`~${w}:${c}/${mm.get(w)}`);
  }
  const status = mapOk && lenOk ? "PASS" : "FAIL";
  console.log(`  ${name}: ${status}  live=${live.length} mat=${mat.length}${words.length ? "  差异: " + words.join(",") : ""}`);
  return status === "PASS";
}

async function main() {
  let dates = process.argv.slice(2);
  if (!dates.length) {
    const r = await db.execute("SELECT DISTINCT crawl_date FROM titles_daily ORDER BY crawl_date");
    dates = r.rows.map((x) => x.crawl_date);
  }
  let allPass = true;
  for (const date of dates) {
    const live = await liveFreq(date);
    const matF = await materialized(date, 0);
    const matM = await materialized(date, 1);
    console.log(`[${date}]`);
    const a = compare("female", live.female, matF);
    const b = compare("male", live.male, matM);
    if (!(a && b)) allPass = false;
  }
  console.log(allPass ? "\n✅ 全部一致（无遗漏/无重复/次数一致）" : "\n❌ 存在不一致");
  process.exit(allPass ? 0 : 1);
}

main().catch((e) => {
  console.error("ERR", e.message);
  process.exit(2);
});
