"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import * as echarts from "echarts";
import { fmt } from "@/lib/format";
import { AXIS_LABEL, BASE_TOOLTIP, CH, SPLIT_LINE } from "@/lib/charts";
import { SEG_ITEM, SEG_WRAP } from "@/lib/ui";
import type { OppPoint } from "@/lib/queries";

const COL = [CH.female, CH.male];

// 四象限底色，与首页「蓝海/红海 读图指南」色块严格一致（勿随意改动）
const C_BLUE = "rgba(59,130,246,0.20)"; // 蓝海 · 左上
const C_RED = "rgba(239,68,68,0.20)"; // 红海 · 右下
const C_PURPLE = "rgba(167,139,250,0.14)"; // 热门 · 右上
const C_GRAY = "rgba(139,152,165,0.12)"; // 冷门 · 左下

type ChFilter = "all" | 0 | 1;

function median(arr: number[]): number {
  if (!arr.length) return 0;
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2);
}

export default function OpportunityChart({
  points,
  medComp,
  medRatio,
}: {
  points: OppPoint[];
  medComp: number;
  medRatio: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<ReturnType<typeof echarts.init> | null>(null);
  const [ch, setCh] = useState<ChFilter>("all");

  // 按频道过滤气泡；单频道时象限中位线按该频道重算，使四象限在该频道内自洽
  const filtered = useMemo(
    () => (ch === "all" ? points : points.filter((p) => Number(p.ch) === ch)),
    [points, ch]
  );
  const mComp = useMemo(
    () => (ch === "all" ? medComp : median(filtered.map((p) => p.comp))),
    [ch, filtered, medComp]
  );
  const mRatio = useMemo(
    () => (ch === "all" ? medRatio : median(filtered.map((p) => p.ratio))),
    [ch, filtered, medRatio]
  );

  // ① 仅初始化一次图表实例（切日不再 dispose+reinit，避免整块闪白）
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, "dark");
    chartRef.current = chart;
    const onR = () => chart.resize();
    window.addEventListener("resize", onR);
    return () => {
      window.removeEventListener("resize", onR);
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  // ② 数据/中位线变化时原地 setOption（notMerge 全量替换，保证旧日数据被清空）
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const maxC = Math.max(...filtered.map((p) => p.comp), 1);
    const maxR = Math.max(...filtered.map((p) => p.ratio), 1);
    const maxT = Math.max(...filtered.map((p) => p.tot), 1);
    // 坐标轴端点（含边距），坐标轴与四象限底色共用，保证底色铺满整个绘图区
    const xMax = Math.ceil(maxC * 1.08);
    const yMax = Math.round(maxR * 1.08 * 100) / 100;
    chart.setOption(
      {
        backgroundColor: "transparent",
        grid: { left: 64, right: 40, top: 44, bottom: 56 },
        tooltip: {
          ...BASE_TOOLTIP,
          trigger: "item",
          formatter: (p: any) => {
            const d = p.data;
            return `${d.cat}（${d.ch === 0 ? "女频" : "男频"}）<br/>新书榜篇均：${fmt(
              d.comp
            )}<br/>阅读榜篇均：${fmt(d.opp)}<br/>总在读：${fmt(
              d.tot
            )}<br/>读者倍数：${d.ratio}×`;
          },
        },
        xAxis: {
          name: "竞争烈度（新书榜篇均在读）",
          nameLocation: "middle",
          nameGap: 32,
          type: "value",
          min: 0,
          max: xMax,
          nameTextStyle: { color: CH.muted },
          axisLabel: { ...AXIS_LABEL, formatter: (v: number) => fmt(v) },
          splitLine: SPLIT_LINE,
          axisLine: { lineStyle: { color: CH.muted } },
        },
        yAxis: {
          name: "读者倍数（阅读榜篇均÷新书榜篇均）",
          nameLocation: "middle",
          nameGap: 44,
          type: "value",
          min: 0,
          max: yMax,
          nameTextStyle: { color: CH.muted },
          axisLabel: { ...AXIS_LABEL, formatter: (v: number) => v.toFixed(1) + "×" },
          splitLine: SPLIT_LINE,
          axisLine: { lineStyle: { color: CH.muted } },
        },
        series: [
          {
            type: "scatter",
            symbolSize: (v: any) => Math.max(10, Math.sqrt(v[2] / maxT) * 46),
            data: filtered.map((p) => ({
              value: [p.comp, p.ratio, p.tot],
              cat: p.cat,
              ch: p.ch,
              ratio: p.ratio,
              comp: p.comp,
              opp: p.opp,
              tot: p.tot,
            })),
            label: {
              show: true,
              position: "top",
              distance: 6,
              formatter: (p: any) => p.data.cat,
              // 标签跟随频道色（粉=女频/青=男频），与气泡同色，便于对应
              color: (p: any) => COL[p.data.ch],
              fontSize: 10,
              textBorderColor: CH.ink,
              textBorderWidth: 2,
            },
            // 重叠仅隐藏、绝不移动（moveOverlap:'none'），标签始终贴住气泡
            labelLayout: { hideOverlap: true, moveOverlap: "none" } as any,
            itemStyle: {
              color: (p: any) => COL[p.data.ch],
              opacity: 0.85,
              borderColor: CH.ink,
            },
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { color: CH.faint, type: "dashed" },
              label: { color: CH.muted },
              data: [
                { yAxis: mRatio, label: { formatter: "倍数中位" } },
                { xAxis: mComp, label: { formatter: "竞争中位" } },
              ],
            },
            // 四象限底色铺满整个绘图区（0~xMax / 0~yMax）
            markArea: {
              silent: true,
              label: { color: CH.txt, fontSize: 13, fontWeight: "bold" },
              data: [
                [
                  { name: "蓝海", xAxis: 0, yAxis: yMax, itemStyle: { color: C_BLUE } },
                  { xAxis: mComp, yAxis: mRatio },
                ],
                [
                  { name: "热门", xAxis: mComp, yAxis: mRatio, itemStyle: { color: C_PURPLE } },
                  { xAxis: xMax, yAxis: yMax },
                ],
                [
                  { name: "冷门", xAxis: 0, yAxis: 0, itemStyle: { color: C_GRAY } },
                  { xAxis: mComp, yAxis: mRatio },
                ],
                [
                  { name: "红海", xAxis: mComp, yAxis: 0, itemStyle: { color: C_RED } },
                  { xAxis: xMax, yAxis: mRatio },
                ],
              ],
            },
          },
        ],
      },
      { notMerge: true }
    );
  }, [filtered, mComp, mRatio]);

  // 分段控件（与趋势动量板块同一交互模式）；选中项保留频道色高亮
  const TABS: { key: ChFilter; label: string; activeCls: string }[] = [
    { key: "all", label: "全部", activeCls: "bg-accent text-ink" },
    { key: 0, label: "女频", activeCls: "bg-female text-ink" },
    { key: 1, label: "男频", activeCls: "bg-male text-ink" },
  ];

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 mb-2">
        <div className={SEG_WRAP}>
          {TABS.map((t) => {
            const active = ch === t.key;
            return (
              <button
                key={String(t.key)}
                onClick={() => setCh(t.key)}
                className={
                  active
                    ? `px-3.5 py-1.5 transition-colors font-medium ${t.activeCls}`
                    : SEG_ITEM
                }
              >
                {t.label}
              </button>
            );
          })}
        </div>
        <span className="text-xs text-muted ml-1">
          {ch === "all"
            ? "全站赛道 · 象限中位线=全站中位数"
            : `仅${ch === 0 ? "女频" : "男频"}赛道 · 象限中位线按该频道重算`}
        </span>
      </div>
      <div ref={ref} style={{ width: "100%", height: 440 }} />
    </div>
  );
}
