/**
 * 全站 UI 类名常量（纯字符串，server/client 组件通用）。
 * 规则约定：
 * - 卡片/面板：rounded-xl；控件（按钮/输入/下拉/Tab）：rounded-lg；胶囊徽章：rounded-full
 * - 输入类控件：bg-ink + focus:border-accent；主按钮：bg-accent text-ink；次按钮：边框幽灵样式
 * - 涨跌语义（中国习惯）：涨=红 text-up，跌=绿 text-down（与 KPI 环比一致，全站唯一口径）
 */

/** 卡片 / 面板容器 */
export const CARD = "bg-panel border border-edge rounded-xl";

/** 主按钮（强调动作：查询 / 关注 / 登录 / 触发采集） */
export const BTN_PRIMARY =
  "bg-accent text-ink rounded-lg px-3 py-1.5 text-sm font-medium transition hover:brightness-110 disabled:opacity-40 disabled:cursor-not-allowed";

/** 次按钮（辅助动作：分页 / 退出 / 测试推送） */
export const BTN_GHOST =
  "border border-edge rounded-lg px-3 py-1.5 text-sm text-muted transition-colors hover:text-txt hover:border-accent disabled:opacity-40 disabled:cursor-not-allowed";

/** 文本输入框 */
export const INPUT =
  "bg-ink border border-edge rounded-lg px-3 py-1.5 text-sm text-txt outline-none transition-colors placeholder:text-muted focus:border-accent";

/** 下拉选择框 */
export const SELECT =
  "bg-ink border border-edge rounded-lg px-2 py-1.5 text-sm text-txt outline-none transition-colors focus:border-accent";

/** 分段切换控件（segmented tabs）外层 */
export const SEG_WRAP =
  "inline-flex rounded-lg border border-edge overflow-hidden text-sm";

/** 分段切换控件：未选中项 */
export const SEG_ITEM =
  "px-3.5 py-1.5 transition-colors bg-panel text-muted hover:text-txt";

/** 表格容器（ overflow 滚动 + 圆角边框） */
export const TABLE_WRAP = "overflow-x-auto border border-edge rounded-lg";

/** 涨（红）/ 跌（绿）文本色 —— 全站唯一涨跌口径 */
export const TXT_UP = "text-up";
export const TXT_DOWN = "text-down";
