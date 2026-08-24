"use client";
import { useEffect, useRef, useState } from "react";
import { fmt } from "@/lib/format";
import { CH } from "@/lib/charts";
import type { Kpi, Opportunity, Trend } from "@/lib/queries";
import type { Titles } from "@/lib/titles";
import OpportunityChart from "@/components/OpportunityChart";
import HBar from "@/components/HBar";
import BooksTable from "@/components/BooksTable";
import TrendMomentum from "@/components/TrendMomentum";
import DateBar from "@/components/DateBar";
import SearchBox from "@/components/SearchBox";

/** 单日看板聚合数据（与 /api/snapshot 返回结构一致） */
export interface SnapshotData {
  dates: string[];
  latest: string;
  selected: string;
  kpi: Kpi;
  prevKpi: Kpi | null;
  opp: Opportunity;
  titles: Titles;
  trend: Trend;
  cats: string[];
}

function Section({
  title,
  desc,
  children,
}: {
  title: string;
  desc?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="bg-panel border border-edge rounded-xl p-4 sm:p-5">
      <h2 className="text-lg font-semibold text-txt mb-1">{title}</h2>
      {desc && <p className="text-sm text-muted mb-3">{desc}</p>}
      {children}
    </section>
  );
}

export default function Dashboard({ initial }: { initial: SnapshotData }) {
  const [data, setData] = useState<SnapshotData>(initial);
  const [selected, setSelected] = useState<string>(initial.selected);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const firstRef = useRef(true);

  /** 切日：原地 fetch /api/snapshot，不整页导航（B 层核心） */
  const changeDate = async (d: string) => {
    if (d === selected) return;
    setSelected(d);
    setLoading(true);
    setError(null);
    try {
      const r = await fetch("/api/snapshot?date=" + encodeURIComponent(d));
      if (!r.ok) throw new Error("HTTP " + r.status);
      const json: SnapshotData = await r.json();
      setData(json);
    } catch (e) {
      setError(e instanceof Error ? e.message : "加载失败");
    } finally {
      setLoading(false);
    }
  };

  // 首屏用 initial（已由 server SSR 提供），之后仅 selected 变化时再拉
  useEffect(() => {
    if (firstRef.current) {
      firstRef.current = false;
      return;
    }
    // URL 同步（直链等价 / 刷新可还原），不触发导航
    window.history.replaceState(null, "", selected === data.latest ? "/" : "/?date=" + selected);
    // 无需在此 fetch：changeDate 已更新 data；此 effect 仅用于 URL 同步。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected]);

  const kpi = data.kpi;
  const prevKpi = data.prevKpi;
  const prevDate = (() => {
    const i = data.dates.indexOf(selected);
    return i > 0 ? data.dates[i - 1] : null;
  })();

  /** 环比涨跌标识：涨=红 ▲，跌=绿 ▼，无前一快照日则不显示（全站唯一涨跌口径） */
  function Delta({ cur, prev }: { cur: number; prev: number | null }) {
    if (prev === null || prev === 0) {
      return <div className="text-[11px] text-muted mt-0.5">首日快照，暂无环比</div>;
    }
    const diff = cur - prev;
    const pct = (diff / prev) * 100;
    if (diff === 0) {
      return (
        <div className="text-[11px] text-muted mt-0.5">— 持平（vs {prevDate}）</div>
      );
    }
    const up = diff > 0;
    return (
      <div
        className={`text-[11px] mt-0.5 font-medium ${up ? "text-up" : "text-down"}`}
      >
        {up ? "▲" : "▼"} {up ? "+" : "-"}
        {fmt(Math.abs(diff))}（{up ? "+" : "-"}
        {Math.abs(pct).toFixed(1)}%）
        <span className="text-muted font-normal"> vs {prevDate}</span>
      </div>
    );
  }

  return (
    <main className="max-w-6xl mx-auto px-4 py-6 space-y-5">
      {/* 切日加载条（仅顶部细条，不遮挡面板） */}
      {loading && (
        <div className="fixed top-0 left-0 right-0 h-0.5 bg-accent animate-pulse z-50" />
      )}

      <header className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-txt">番茄小说榜单情报台</h1>
          <p className="text-sm text-muted">
            面向网文作者 · 平台趋势 · 赛道机会 · 创作策略
          </p>
        </div>
        <SearchBox />
      </header>

      <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-3 gap-3">
        {/* ① 数据日期 + 快照日历（受控：点击即切日，不整页刷新） */}
        <div className="bg-panel border border-edge rounded-xl p-3">
          <div className="text-xs text-muted">数据日期</div>
          <div className="mt-1">
            <DateBar dates={data.dates} selected={selected} latest={data.latest} onSelect={changeDate} />
          </div>
          <div className="text-[11px] text-muted mt-1">
            {selected === data.latest ? "最新快照 · 点击日期可回看历史" : `历史快照 · 最新为 ${data.latest}`}
          </div>
        </div>
        {/* ② 总在读 + 环比 */}
        <div className="bg-panel border border-edge rounded-xl p-3">
          <div className="text-xs text-muted">总在读</div>
          <div className="text-xl font-bold text-txt mt-1">{fmt(kpi.totalReaders)}</div>
          <Delta cur={kpi.totalReaders} prev={prevKpi?.totalReaders ?? null} />
        </div>
        {/* ③ 书目数 + 环比 */}
        <div className="bg-panel border border-edge rounded-xl p-3">
          <div className="text-xs text-muted">书目数</div>
          <div className="text-xl font-bold text-txt mt-1">{fmt(kpi.books)}</div>
          <Delta cur={kpi.books} prev={prevKpi?.books ?? null} />
        </div>
      </section>

      {error && (
        <div className="bg-down/10 border border-down/40 text-down text-sm rounded-lg px-3 py-2">
          快照加载失败：{error}（请重试）
        </div>
      )}

      <Section
        title="① 赛道机会矩阵"
        desc="气泡=分类（女频粉/男频青），X=竞争烈度(新书榜篇均在读，越大越卷) Y=读者倍数(阅读榜篇均÷新书榜篇均，越大越蓝海) 气泡大小=总在读；左上=蓝海（低竞争·高读者倍数），右下=红海（高竞争·低读者倍数）。"
      >
        <OpportunityChart
          points={data.opp.points}
          medComp={data.opp.medComp}
          medRatio={data.opp.medRatio}
        />
        <aside className="mt-4 bg-panel border border-edge rounded-xl p-4 text-sm">
          <h3 className="font-semibold text-txt mb-3">蓝海 / 红海 读图指南</h3>
          <ul className="grid sm:grid-cols-2 lg:grid-cols-4 gap-x-4 gap-y-3">
            <li className="flex gap-2">
              <span className="mt-0.5 w-3 h-3 rounded-sm shrink-0 bg-[#3b82f6]/40 border border-[#3b82f6]" />
              <span>
                <b className="text-txt">蓝海 · 左上</b>：低竞争 · 高读者倍数
                <span className="block text-muted">最值得切入，单位竞争换来的读者最多。</span>
              </span>
            </li>
            <li className="flex gap-2">
              <span className="mt-0.5 w-3 h-3 rounded-sm shrink-0 bg-[#ef4444]/40 border border-[#ef4444]" />
              <span>
                <b className="text-txt">红海 · 右下</b>：高竞争 · 低读者倍数
                <span className="block text-muted">慎入，新人很难突围。</span>
              </span>
            </li>
            <li className="flex gap-2">
              <span className="mt-0.5 w-3 h-3 rounded-sm shrink-0 bg-[#a78bfa]/40 border border-[#a78bfa]" />
              <span>
                <b className="text-txt">热门 · 右上</b>：高竞争 · 高读者倍数
                <span className="block text-muted">卷但天花板高，适合有实力的作者。</span>
              </span>
            </li>
            <li className="flex gap-2">
              <span className="mt-0.5 w-3 h-3 rounded-sm shrink-0 bg-[#8b98a5]/40 border border-[#8b98a5]" />
              <span>
                <b className="text-txt">冷门 · 左下</b>：低竞争 · 低读者倍数
                <span className="block text-muted">小众市场，流量有限。</span>
              </span>
            </li>
          </ul>
          <p className="mt-3 pt-3 border-t border-edge text-xs text-muted">
            虚线为竞争烈度 / 读者倍数中位线，把图分成四象限；气泡颜色区分女频/男频。背景配色与上方四象限说明一一对应。
          </p>
        </aside>
      </Section>

      <Section
        title="推荐赛道 蓝海榜（读者倍数 = 阅读榜篇均 ÷ 新书榜篇均）"
        desc="仅收录在机会矩阵中落入「蓝海」象限（低竞争 · 高读者倍数）的赛道，与上方四象限配色/读图指南严格一致；倍数越高越优先。按频道拆分："
      >
        <div className="grid md:grid-cols-2 gap-4">
          <HBar
            title={`女频蓝海赛道（共 ${data.opp.oppTopFemale.length} 条）`}
            color={CH.female}
            data={data.opp.oppTopFemale.map((o) => ({ word: o.cat, count: o.ratio }))}
          />
          <HBar
            title={`男频蓝海赛道（共 ${data.opp.oppTopMale.length} 条）`}
            color={CH.male}
            data={data.opp.oppTopMale.map((o) => ({ word: o.cat, count: o.ratio }))}
          />
        </div>
      </Section>

      <Section
        title="② 标题 / 开篇范式"
        desc="榜单书名高频词汇（jieba 分词，已过滤标点/单字与停用词），给命名与开篇钩子参考。"
      >
        <div className="grid md:grid-cols-2 gap-4">
          <HBar title="女频高频词" color={CH.female} data={data.titles.female} />
          <HBar title="男频高频词" color={CH.male} data={data.titles.male} />
        </div>
      </Section>

      <Section
        title="③ 跨日趋势动量（按榜单分类细化）"
        desc="基于榜单在读增量（最新一日 vs 前一日）找正在冒头的黑马。右上角可切换「新书榜 / 阅读榜」对照两种视角：新书榜=近期上架书涨势（黑马信号更纯粹），阅读榜=存量累计在读（反映整体热度）。先按频道 / 分类锁定你所在的赛道，再看该分类里正在涨的黑马书=对标书（可点进轨迹页学习模仿）。"
      >
        <TrendMomentum trend={data.trend} />
      </Section>

      <Section
        title="交互式榜单浏览器"
        desc="按书名/作者搜索，频道/榜单/分类筛选，点击表头排序。"
      >
        <BooksTable cats={data.cats} selectedDate={selected} />
      </Section>
    </main>
  );
}
