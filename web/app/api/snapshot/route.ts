import { NextRequest, NextResponse } from "next/server";
import { getDb, allDates } from "@/lib/db";
import {
  getKpi,
  getOpportunity,
  getTrend,
  allCats,
} from "@/lib/queries";
import { getTitles } from "@/lib/titles";

// 数据按日 append-only，新采集后由 A2 的 TTL 缓存在数分钟后自然失效；
// 这里关闭默认缓存，确保始终走 withCache（而非 CDN/代理缓存）。
export const dynamic = "force-dynamic";

/**
 * 单日看板聚合接口：切历史快照时，前端只打这一发请求即可拿到该日全部面板数据，
 * 不再整页 SSR 重渲染。返回结构与首页首屏 initial 完全一致。
 */
export async function GET(req: NextRequest) {
  const db = getDb();
  const dates = await allDates(db);
  const latest = dates[dates.length - 1] ?? "";
  const param = req.nextUrl.searchParams.get("date");
  const selected = param && dates.includes(param) ? param : latest;

  const [kpi, opp, titles, trend, cats] = await Promise.all([
    getKpi(db, selected),
    getOpportunity(db, selected),
    getTitles(db, selected),
    getTrend(db, selected),
    allCats(db),
  ]);

  // 前一快照日 KPI（用于环比涨跌），与首页口径一致
  const selIdx = dates.indexOf(selected);
  const prevDate = selIdx > 0 ? dates[selIdx - 1] : null;
  const prevKpi = prevDate ? await getKpi(db, prevDate) : null;

  return NextResponse.json({
    dates,
    latest,
    selected,
    kpi,
    prevKpi,
    opp,
    titles,
    trend,
    cats,
  });
}
