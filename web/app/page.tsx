import { getDb, allDates } from "@/lib/db";
import {
  getKpi,
  getOpportunity,
  getTrend,
  allCats,
} from "@/lib/queries";
import { getTitles } from "@/lib/titles";
import Dashboard, { type SnapshotData } from "@/components/Dashboard";

export const dynamic = "force-dynamic";

/**
 * 首页：服务端组件只做「首屏 SSR」——读 ?date 初始数据，把单日看板交给客户端
 * <Dashboard> 壳。之后切历史快照由 Dashboard 原地 fetch /api/snapshot 完成，
 * 不再整页导航（B 层架构改造）。保留 ?date= 直链等价性。
 */
export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ date?: string }>;
}) {
  const db = getDb();
  const dates = await allDates(db);
  const latest = dates[dates.length - 1] ?? "";
  const sp = await searchParams;
  const selected = sp.date && dates.includes(sp.date) ? sp.date : latest;

  const [kpi, opp, titles, trend, cats] = await Promise.all([
    getKpi(db, selected),
    getOpportunity(db, selected),
    getTitles(db, selected),
    getTrend(db, selected),
    allCats(db),
  ]);
  // 前一快照日 KPI（用于环比涨跌），与 /api/snapshot 口径一致
  const selIdx = dates.indexOf(selected);
  const prevDate = selIdx > 0 ? dates[selIdx - 1] : null;
  const prevKpi = prevDate ? await getKpi(db, prevDate) : null;

  const initial: SnapshotData = {
    dates,
    latest,
    selected,
    kpi,
    prevKpi,
    opp,
    titles,
    trend,
    cats,
  };

  return <Dashboard initial={initial} />;
}
