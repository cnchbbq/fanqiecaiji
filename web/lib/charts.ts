/**
 * ECharts 全站统一主题常量（与 tailwind.config.ts 的 token 一一对应）。
 * 所有图表组件从这里取色，避免散落硬编码 hex。
 *
 * 配色语义：
 * - female/male：频道色（女频粉 / 男频青）
 * - accent：主强调紫（Tab 选中、链接、强调线）
 * - up/down：涨跌（涨红 #f87171 / 跌绿 #34d399，中国习惯，与 KPI 环比一致）
 * - 四象限底色在 OpportunityChart 内定义，须与首页「读图指南」色块严格一致，不在此收敛
 */
export const CH = {
  ink: "#0d1117",
  panel: "#161b22",
  edge: "#21262d",
  axis: "#30363d",
  txt: "#cdd9e5",
  muted: "#8b98a5",
  faint: "#7d8590",
  female: "#ff7eb6",
  male: "#22d3ee",
  accent: "#a78bfa",
  up: "#f87171", // 涨 · 红（red-400）
  down: "#34d399", // 跌 · 绿（emerald-400）
  warn: "#fbbf24", // 提示 · 琥珀（amber-400）
} as const;

/** 统一 tooltip：暗色面板底 + edge 描边 + txt 文本 */
export const BASE_TOOLTIP = {
  backgroundColor: CH.panel,
  borderColor: CH.edge,
  borderWidth: 1,
  textStyle: { color: CH.txt, fontSize: 12 },
  extraCssText:
    "box-shadow:0 4px 16px rgba(0,0,0,.45);border-radius:8px;padding:8px 10px;",
} as const;

/** 统一坐标轴文字 */
export const AXIS_LABEL = { color: CH.muted } as const;

/** 统一分割线 */
export const SPLIT_LINE = { lineStyle: { color: CH.edge } } as const;

/** 统一轴线 */
export const AXIS_LINE = { lineStyle: { color: CH.axis } } as const;

/** 统一图例文字 */
export const LEGEND_TEXT = { color: CH.muted } as const;
