"use client";
import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { fmt } from "@/lib/format";
import { AXIS_LABEL, BASE_TOOLTIP, CH, SPLIT_LINE } from "@/lib/charts";

export default function HBar({
  title,
  data,
  color,
}: {
  title: string;
  data: { word: string; count: number }[];
  color: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<ReturnType<typeof echarts.init> | null>(null);

  // ① 仅初始化一次图表实例（切日不再 dispose+reinit）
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

  // ② 数据变化时原地 setOption（notMerge 全量替换，旧日数据被清空）
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const d = [...data].reverse();
    chart.setOption(
      {
        backgroundColor: "transparent",
        title: { text: title, left: "center", textStyle: { color: CH.txt, fontSize: 14 } },
        grid: { left: 10, right: 48, top: 44, bottom: 10, containLabel: true },
        tooltip: { ...BASE_TOOLTIP, trigger: "axis", axisPointer: { type: "shadow" } },
        xAxis: { type: "value", axisLabel: AXIS_LABEL, splitLine: SPLIT_LINE },
        yAxis: {
          type: "category",
          data: d.map((x) => x.word),
          axisLabel: AXIS_LABEL,
        },
        series: [
          {
            type: "bar",
            data: d.map((x) => x.count),
            itemStyle: { color, borderRadius: [0, 4, 4, 0] },
            label: {
              show: true,
              position: "right",
              color: CH.txt,
              formatter: (p: any) =>
                p.value >= 100 ? fmt(p.value) : Number(p.value).toFixed(2).replace(/\.?0+$/, "") + "×",
            },
          },
        ],
      },
      { notMerge: true }
    );
  }, [title, data, color]);
  return <div ref={ref} style={{ width: "100%", height: 380 }} />;
}
