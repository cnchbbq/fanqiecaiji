"use client";
import { useMemo, useState } from "react";
import { fmt } from "@/lib/format";
import { CH } from "@/lib/queries";
import { SEG_ITEM, SEG_WRAP, SELECT } from "@/lib/ui";
import type { Trend, TrendBook, TrendTrack } from "@/lib/queries";

function chTextCls(ch: number): string {
  return ch === 0 ? "text-female" : "text-male";
}
function chBadgeCls(ch: number): string {
  return ch === 0 ? "bg-female/15 text-female" : "bg-male/15 text-male";
}

/**
 * 排名变化徽章：新上榜 / 上升▲ / 持平 / 下降▼
 * 涨跌口径（全站统一，与首页 KPI 环比一致）：排名上升=红，下降=绿。
 */
function rankBadge(b: TrendBook): { text: string; cls: string } {
  if (b.prevRank == null)
    return { text: "新上榜", cls: "bg-amber-400/15 text-amber-300" };
  if (b.curRank < b.prevRank)
    return {
      text: `#${b.prevRank}→#${b.curRank} ▲`,
      cls: "bg-up/15 text-up",
    };
  if (b.curRank === b.prevRank)
    return { text: `#${b.prevRank}→#${b.curRank}`, cls: "bg-panel text-muted" };
  return {
    text: `#${b.prevRank}→#${b.curRank} ▼`,
    cls: "bg-down/15 text-down",
  };
}

const BOARD_NAME: Record<number, string> = { 1: "新书榜", 2: "阅读榜" };

export default function TrendMomentum({ trend }: { trend: Trend }) {
  const [board, setBoard] = useState<number>(1); // 默认新书榜（对标价值更高）
  const [channel, setChannel] = useState<string>("all");
  const [cat, setCat] = useState<string>("");

  // 当前选中榜单的数据集（服务端已同时算好两套，切换零延迟）
  const data = trend.boards[board] ?? {
    tracks: [] as TrendTrack[],
    horsesByCat: {} as Record<string, TrendBook[]>,
    allHorses: [] as TrendBook[],
  };

  // 选中频道下可用的分类列表（去重排序）
  const cats = useMemo(() => {
    const s = new Set<string>();
    for (const t of data.tracks) {
      if (channel === "all" || String(t.channel) === channel) s.add(t.cat);
    }
    return [...s].sort();
  }, [data.tracks, channel]);

  // 概览：按频道过滤后的升温赛道
  const viewTracks = useMemo(
    () =>
      data.tracks.filter(
        (t) => channel === "all" || String(t.channel) === channel
      ),
    [data.tracks, channel]
  );

  // 动量条形相对最大值（最大赛道增量），用于条形宽度比例
  const maxDelta = useMemo(
    () => Math.max(1, ...viewTracks.map((t) => Math.abs(t.delta))),
    [viewTracks]
  );

  // 下钻：选中分类后的对标黑马书（可能跨频道同名，合并后按 delta 降序）
  const drill = useMemo(() => {
    if (!cat)
      return { books: [] as TrendBook[], delta: 0, count: 0 };
    let books: TrendBook[] = [];
    let delta = 0;
    let count = 0;
    for (const t of data.tracks) {
      if (t.cat !== cat) continue;
      if (channel !== "all" && String(t.channel) !== channel) continue;
      books = books.concat(data.horsesByCat[`${t.channel}|${t.cat}`] || []);
      delta += t.delta;
      count += t.books;
    }
    books.sort((a, b) => b.delta - a.delta);
    return { books, delta, count };
  }, [cat, channel, data.tracks, data.horsesByCat]);

  if (!trend.available) {
    return (
      <div className="text-sm text-muted bg-panel border border-edge rounded-lg p-4">
        {trend.note}（已采集日期：{(trend.dates || []).join("、") || "无"}）
      </div>
    );
  }

  const pickTrack = (t: TrendTrack) => {
    setChannel(String(t.channel));
    setCat(t.cat);
  };

  return (
    <div className="space-y-4">
      {/* 控件：榜单切换 + 频道 Tab + 分类下拉（统一分段控件样式） */}
      <div className="flex flex-wrap items-center gap-2">
        <div className={SEG_WRAP}>
          {[
            [1, "新书榜"],
            [2, "阅读榜"],
          ].map(([v, l]) => (
            <button
              key={v}
              onClick={() => setBoard(Number(v))}
              className={
                board === Number(v)
                  ? "px-3.5 py-1.5 transition-colors bg-accent text-ink font-medium"
                  : SEG_ITEM
              }
            >
              {l}
            </button>
          ))}
        </div>
        <div className={SEG_WRAP}>
          {[
            ["all", "全部"],
            ["0", "女频"],
            ["1", "男频"],
          ].map(([v, l]) => (
            <button
              key={v}
              onClick={() => {
                setChannel(v);
                setCat("");
              }}
              className={
                channel === v
                  ? "px-3.5 py-1.5 transition-colors bg-accent text-ink font-medium"
                  : SEG_ITEM
              }
            >
              {l}
            </button>
          ))}
        </div>
        <select
          value={cat}
          onChange={(e) => setCat(e.target.value)}
          className={SELECT}
        >
          <option value="">全部分类（概览）</option>
          {cats.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        {cat && (
          <button
            onClick={() => setCat("")}
            className="text-xs text-muted hover:text-txt underline underline-offset-2"
          >
            ← 返回概览
          </button>
        )}
        <span className="text-xs text-muted ml-auto">
          对标口径：{BOARD_NAME[board]}在读增量（{trend.prev} → {trend.cur}）
        </span>
      </div>

      {!cat ? (
        /* 概览：升温最快赛道（卡片 + 动量条形） */
        <div>
          <div className="flex items-baseline justify-between mb-3">
            <h3 className="text-sm font-medium text-txt">
              升温最快赛道 Top{Math.min(12, viewTracks.length)}
            </h3>
            <span className="text-xs text-muted">
              点击下方赛道，进入该分类对标黑马书
            </span>
          </div>
          <div className="grid sm:grid-cols-2 gap-x-5 gap-y-2.5">
            {viewTracks.slice(0, 12).map((t, i) => {
              const pos = t.delta >= 0;
              const pct = Math.max(2, (Math.abs(t.delta) / maxDelta) * 100);
              return (
                <button
                  key={i}
                  onClick={() => pickTrack(t)}
                  className="group text-left bg-ink/40 border border-edge rounded-lg px-3 py-2 hover:border-accent hover:bg-ink/70 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="truncate text-sm">
                      <span className={chTextCls(t.channel)}>
                        #{i + 1} {CH[t.channel]}·
                      </span>
                      <span className="text-txt">{t.cat}</span>
                      {t.topBooks[0] && (
                        <span className="text-muted text-xs">
                          （例：{t.topBooks[0].title}）
                        </span>
                      )}
                    </span>
                    <span
                      className={`text-sm font-semibold whitespace-nowrap ${
                        pos ? "text-up" : "text-down"
                      }`}
                    >
                      {pos ? "+" : ""}
                      {fmt(t.delta)}
                    </span>
                  </div>
                  <div className="h-1.5 rounded-full bg-ink overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        pos ? "bg-up" : "bg-down"
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </button>
              );
            })}
            {viewTracks.length === 0 && (
              <div className="text-muted text-sm col-span-2">
                该频道暂无数据
              </div>
            )}
          </div>
        </div>
      ) : (
        /* 下钻：对标黑马书（卡片网格） */
        <div>
          {/* 头部统计胶囊 */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 mb-3">
            <h3 className="text-sm font-semibold">
              <span className={chTextCls(drill.books[0]?.ch ?? 0)}>{cat}</span>
              <span className="text-txt"> · 对标黑马书</span>
            </h3>
            <span className="inline-flex items-center gap-1 text-xs bg-ink/40 border border-edge rounded-full px-2.5 py-0.5">
              <span className="text-muted">赛道动量</span>
              <span
                className={`font-medium ${
                  drill.delta >= 0 ? "text-up" : "text-down"
                }`}
              >
                {drill.delta >= 0 ? "+" : ""}
                {fmt(drill.delta)}
              </span>
            </span>
            <span className="inline-flex items-center gap-1 text-xs bg-ink/40 border border-edge rounded-full px-2.5 py-0.5">
              <span className="text-muted">上榜书</span>
              <span className="text-txt font-medium">{drill.count}</span>
            </span>
            <span className="inline-flex items-center gap-1 text-xs bg-ink/40 border border-edge rounded-full px-2.5 py-0.5">
              <span className="text-muted">榜单</span>
              <span className="text-txt font-medium">{BOARD_NAME[board]}</span>
            </span>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {drill.books.slice(0, 15).map((b, i) => {
              const pos = b.delta >= 0;
              const rb = rankBadge(b);
              return (
                <a
                  key={b.book_id}
                  href={`/book/${b.book_id}`}
                  className="group block bg-ink/40 border border-edge rounded-lg p-3 hover:border-accent hover:bg-ink/70 transition-colors"
                >
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <span className="text-[13px] text-muted">#{i + 1}</span>
                    <span
                      className={`text-base font-bold whitespace-nowrap ${
                        pos ? "text-up" : "text-down"
                      }`}
                    >
                      {pos ? "+" : ""}
                      {fmt(b.delta)}
                    </span>
                  </div>
                  <div className="text-sm text-txt font-medium leading-snug mb-2 line-clamp-2 group-hover:text-accent">
                    {b.title}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`text-[11px] px-1.5 py-0.5 rounded ${chBadgeCls(
                        b.ch
                      )}`}
                    >
                      {CH[b.ch]}
                    </span>
                    <span
                      className={`text-[11px] px-1.5 py-0.5 rounded ${rb.cls}`}
                    >
                      {rb.text}
                    </span>
                    <span className="text-[11px] text-muted">
                      在读 {fmt(b.cur)}
                    </span>
                  </div>
                </a>
              );
            })}
            {drill.books.length === 0 && (
              <div className="text-muted text-sm col-span-full">
                该分类暂无在读变化数据
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
