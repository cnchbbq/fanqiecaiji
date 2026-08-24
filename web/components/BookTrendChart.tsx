"use client";
import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { fmt } from "@/lib/format";
import {
  AXIS_LABEL,
  AXIS_LINE,
  BASE_TOOLTIP,
  CH,
  LEGEND_TEXT,
  SPLIT_LINE,
} from "@/lib/charts";

export default function BookTrendChart({
  points,
}: {
  points: { date: string; bestRank: number; maxReaders: number; boards: number }[];
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, "dark");
    const dates = points.map((p) => p.date);
    chart.setOption({
      backgroundColor: "transparent",
      textStyle: { color: CH.txt },
      tooltip: {
        ...BASE_TOOLTIP,
        trigger: "axis",
        formatter: (ps: any) => {
          const i = ps[0].dataIndex;
          const p = points[i];
          return `${p.date}<br/>最好排名：${p.bestRank}　·　在读：${fmt(
            p.maxReaders
          )}<br/>出现榜单：${p.boards} 个`;
        },
      },
      legend: {
        data: ["最好排名", "在读"],
        textStyle: LEGEND_TEXT,
        top: 0,
      },
      grid: { left: "3%", right: "4%", top: 40, bottom: 28, containLabel: true },
      xAxis: {
        type: "category",
        data: dates,
        axisLine: AXIS_LINE,
        axisLabel: { ...AXIS_LABEL, fontSize: 11 },
      },
      yAxis: [
        {
          type: "value",
          name: "排名",
          inverse: true, // 排名越小越好 → 放上方
          nameTextStyle: AXIS_LABEL,
          axisLabel: AXIS_LABEL,
          splitLine: SPLIT_LINE,
        },
        {
          type: "value",
          name: "在读",
          nameTextStyle: AXIS_LABEL,
          axisLabel: { ...AXIS_LABEL, formatter: (v: number) => fmt(v) },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "最好排名",
          type: "line",
          smooth: true,
          symbolSize: 6,
          data: points.map((p) => p.bestRank),
          itemStyle: { color: CH.accent },
          lineStyle: { width: 2 },
          areaStyle: { opacity: 0.08, color: CH.accent },
        },
        {
          name: "在读",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 6,
          data: points.map((p) => p.maxReaders),
          itemStyle: { color: CH.male },
          lineStyle: { width: 2 },
        },
      ],
    });
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, [points]);

  return <div ref={ref} style={{ width: "100%", height: 320 }} />;
}
