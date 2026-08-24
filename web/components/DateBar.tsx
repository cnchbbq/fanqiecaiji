"use client";
import { useState } from "react";

/**
 * 快照日历控件：弹出月历，仅高亮「有采集快照」的日期，点击即切到该日看板。
 * 受控组件：点击通过 onSelect(date) 回调上抛，由父级（Dashboard）决定如何切日
 * （B 层改为原地 fetch /api/snapshot，不再整页 router.push 刷新）。
 * selected 为当前快照日，latest 为最新日。
 */
export default function DateBar({
  dates,
  selected,
  latest,
  onSelect,
}: {
  dates: string[];
  selected: string;
  latest: string;
  onSelect: (date: string) => void;
}) {
  const [open, setOpen] = useState(false);

  const base = new Date((selected || dates[0] || "") + "T00:00:00");
  const year = base.getFullYear();
  const month = base.getMonth(); // 0-11
  const firstDay = new Date(year, month, 1).getDay(); // 0=周日
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const dateSet = new Set(dates);
  const weekNames = ["日", "一", "二", "三", "四", "五", "六"];

  const pick = (d: string) => {
    setOpen(false);
    onSelect(d);
  };

  const cells: (string | null)[] = [];
  for (let i = 0; i < firstDay; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) {
    const mm = String(month + 1).padStart(2, "0");
    const dd = String(d).padStart(2, "0");
    cells.push(`${year}-${mm}-${dd}`);
  }

  const isLatest = selected === latest;

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-2 bg-panel border border-edge rounded-lg px-3 py-1.5 text-sm text-txt hover:border-accent transition-colors"
      >
        <span>📅</span>
        <span className="font-medium">{selected}</span>
        {isLatest ? (
          <span className="text-[11px] text-emerald-400">最新</span>
        ) : (
          <span className="text-[11px] text-amber-400">历史快照</span>
        )}
        <span className="text-muted">▾</span>
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-20" onClick={() => setOpen(false)} />
          <div className="absolute z-30 mt-2 right-0 w-64 bg-panel border border-edge rounded-xl p-3 shadow-xl">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-semibold text-txt">
                {year} 年 {month + 1} 月
              </span>
              <button
                onClick={() => {
                  setOpen(false);
                  onSelect(latest);
                }}
                className="text-[11px] text-accent hover:underline"
              >
                ← 回到最新
              </button>
            </div>
            <div className="grid grid-cols-7 gap-1 text-center text-[11px] text-muted mb-1">
              {weekNames.map((w) => (
                <div key={w}>{w}</div>
              ))}
            </div>
            <div className="grid grid-cols-7 gap-1">
              {cells.map((c, i) => {
                if (c === null) return <div key={"e" + i} className="h-8" />;
                const has = dateSet.has(c);
                const isSel = c === selected;
                return (
                  <button
                    key={c}
                    disabled={!has}
                    onClick={() => pick(c)}
                    className={[
                      "h-8 rounded text-[12px] transition-colors",
                      !has
                        ? "text-muted/30 cursor-not-allowed"
                        : isSel
                        ? "bg-accent text-ink font-semibold"
                        : "text-txt hover:bg-edge",
                    ].join(" ")}
                    title={has ? c : "无快照"}
                  >
                    {Number(c.slice(8, 10))}
                  </button>
                );
              })}
            </div>
            <p className="mt-2 text-[11px] text-muted leading-snug">
              仅高亮日期有采集快照，点击即可回看当日榜单与跨日趋势。
            </p>
          </div>
        </>
      )}
    </div>
  );
}
