// M1 QA：验证 getOpportunity 的 N+1(旧) 与 GROUP BY(新) 两种实现对真实数据库输出逐字段一致。
// 纯 JS 复现，不依赖 TS 编译；从 web/node_modules 解析 @libsql/client。
import { createClient } from "@libsql/client";

const db = createClient({ url: "file:../fanqie_rank.db" });

function median(arr) {
  if (!arr.length) return 0;
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2);
}
function classify(p, medComp, medRatio) {
  const lowComp = p.comp < medComp;
  const highRatio = p.ratio > medRatio;
  if (lowComp && highRatio) return "蓝海";
  if (!lowComp && !highRatio) return "红海";
  if (!lowComp && highRatio) return "热门";
  return "冷门";
}

// —— 旧实现：N+1 ——
async function oldOpp(db, d) {
  const cats = await db.execute({ sql: `SELECT DISTINCT cat_name, channel FROM rank_daily WHERE rank_type=2 AND crawl_date=?`, args: [d] });
  const points = [];
  for (const c of cats.rows) {
    const cat = c.cat_name, ch = Number(c.channel);
    const compR = await db.execute({ sql: `SELECT AVG(readers) a FROM rank_daily WHERE crawl_date=? AND rank_type=1 AND cat_name=? AND channel=?`, args: [d, cat, ch] });
    const oppR = await db.execute({ sql: `SELECT AVG(readers) a, SUM(readers) s FROM rank_daily WHERE crawl_date=? AND rank_type=2 AND cat_name=? AND channel=?`, args: [d, cat, ch] });
    const comp = Math.round(Number(compR.rows[0].a) || 0);
    const opp = Math.round(Number(oppR.rows[0].a) || 0);
    const tot = Number(oppR.rows[0].s) || 0;
    const ratio = comp > 0 ? Math.round((opp / comp) * 100) / 100 : 0;
    if (comp > 0) points.push({ cat, ch, comp, opp, tot, ratio });
  }
  points.sort((x, y) => (x.cat === y.cat ? x.ch - y.ch : x.cat < y.cat ? -1 : 1));
  const medComp = median(points.map((p) => p.comp));
  const medRatio = median(points.map((p) => p.ratio));
  const isBlue = (p) => classify(p, medComp, medRatio) === "蓝海";
  const oppTop = [...points].filter(isBlue).sort((a, b) => b.ratio - a.ratio).slice(0, 10);
  return { points, oppTop };
}

// —— 新实现：GROUP BY ——
async function newOpp(db, d) {
  const compR = await db.execute({ sql: `SELECT cat_name, channel, AVG(readers) a FROM rank_daily WHERE crawl_date=? AND rank_type=1 GROUP BY cat_name, channel`, args: [d] });
  const compMap = new Map();
  for (const r of compR.rows) compMap.set(`${r.cat_name}|${r.channel}`, Math.round(Number(r.a) || 0));
  const oppR = await db.execute({ sql: `SELECT cat_name, channel, AVG(readers) a, SUM(readers) s FROM rank_daily WHERE crawl_date=? AND rank_type=2 GROUP BY cat_name, channel`, args: [d] });
  const points = [];
  for (const r of oppR.rows) {
    const cat = r.cat_name, ch = Number(r.channel);
    const comp = compMap.get(`${cat}|${ch}`) || 0;
    const opp = Math.round(Number(r.a) || 0);
    const tot = Number(r.s) || 0;
    const ratio = comp > 0 ? Math.round((opp / comp) * 100) / 100 : 0;
    if (comp > 0) points.push({ cat, ch, comp, opp, tot, ratio });
  }
  points.sort((x, y) => (x.cat === y.cat ? x.ch - y.ch : x.cat < y.cat ? -1 : 1));
  const medComp = median(points.map((p) => p.comp));
  const medRatio = median(points.map((p) => p.ratio));
  const isBlue = (p) => classify(p, medComp, medRatio) === "蓝海";
  const oppTop = [...points].filter(isBlue).sort((a, b) => b.ratio - a.ratio).slice(0, 10);
  return { points, oppTop };
}

function deepEq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

const dates = (await db.execute("SELECT DISTINCT crawl_date d FROM rank_daily ORDER BY d DESC")).rows.map((r) => r.d);
const pick = [dates[0], dates[Math.floor(dates.length / 2)], dates[dates.length - 1]];

let allPass = true;
for (const d of pick) {
  const t0 = Date.now();
  const o = await oldOpp(db, d);
  const tOld = Date.now() - t0;
  const t1 = Date.now();
  const n = await newOpp(db, d);
  const tNew = Date.now() - t1;
  const okPoints = deepEq(o.points, n.points);
  const okTop = deepEq(o.oppTop, n.oppTop);
  const pass = okPoints && okTop;
  allPass = allPass && pass;
  console.log(`\n日期 ${d}: points=${o.points.length} 旧N+1=${tOld}ms 新GROUPBY=${tNew}ms`);
  console.log(`  points 逐字段一致: ${okPoints ? "PASS" : "FAIL"}`);
  console.log(`  oppTop 一致: ${okTop ? "PASS" : "FAIL"}`);
  if (!okPoints) {
    const N = Math.max(o.points.length, n.points.length);
    for (let i = 0; i < N; i++) {
      if (JSON.stringify(o.points[i]) !== JSON.stringify(n.points[i])) {
        console.log(`  首个差异@${i}: 旧=${JSON.stringify(o.points[i])} 新=${JSON.stringify(n.points[i])}`);
        break;
      }
    }
  }
}
console.log(`\n=== 总体: ${allPass ? "全部 PASS" : "存在 FAIL"} ===`);
process.exit(allPass ? 0 : 1);
