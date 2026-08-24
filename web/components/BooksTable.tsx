"use client";
import { useEffect, useState } from "react";
import { fmt } from "@/lib/format";
import { CH } from "@/lib/queries";
import { BTN_GHOST, BTN_PRIMARY, INPUT, SELECT, TABLE_WRAP } from "@/lib/ui";

const COLS = [
  { key: "rank_pos", label: "排名" },
  { key: "title", label: "书名" },
  { key: "author", label: "作者" },
  { key: "cat_name", label: "分类" },
  { key: "readers", label: "在读" },
  { key: "word_count", label: "字数" },
  { key: "isComplete", label: "状态" },
];

export default function BooksTable({
  cats,
  selectedDate,
  initialQ,
}: {
  cats: string[];
  selectedDate?: string;
  /** 初始搜索关键词（来自 /search?q=），组件随 key 变化重挂载时生效 */
  initialQ?: string;
}) {
  const [q, setQ] = useState(initialQ ?? "");
  const [channel, setChannel] = useState("");
  const [rankType, setRankType] = useState("");
  const [cat, setCat] = useState("");
  const [sort, setSort] = useState("rank_pos");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<any>({ rows: [], total: 0, pageSize: 50 });
  const [loading, setLoading] = useState(false);

  const load = async (p = page) => {
    setLoading(true);
    const params = new URLSearchParams();
    if (selectedDate) params.set("date", selectedDate);
    if (q) params.set("q", q);
    if (channel) params.set("channel", channel);
    if (rankType) params.set("rankType", rankType);
    if (cat) params.set("cat", cat);
    params.set("sort", sort);
    params.set("order", order);
    params.set("page", String(p));
    const r = await fetch("/api/books?" + params.toString());
    const j = await r.json();
    setData(j);
    setLoading(false);
  };

  useEffect(() => {
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDate]);

  const onSort = (key: string) => {
    if (sort === key) {
      setOrder(order === "asc" ? "desc" : "asc");
    } else {
      setSort(key);
      setOrder("asc");
    }
    setTimeout(() => load(1), 0);
  };

  const totalPages = Math.max(1, Math.ceil(data.total / data.pageSize));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 items-center">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") load(1);
          }}
          placeholder="搜书名 / 作者"
          className={INPUT + " w-48"}
        />
        <select
          value={channel}
          onChange={(e) => setChannel(e.target.value)}
          className={SELECT}
        >
          <option value="">全部频道</option>
          <option value="0">女频</option>
          <option value="1">男频</option>
        </select>
        <select
          value={rankType}
          onChange={(e) => setRankType(e.target.value)}
          className={SELECT}
        >
          <option value="">全部榜单</option>
          <option value="2">阅读榜</option>
          <option value="1">新书榜</option>
        </select>
        <select
          value={cat}
          onChange={(e) => setCat(e.target.value)}
          className={SELECT}
        >
          <option value="">全部分类</option>
          {cats.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button onClick={() => load(1)} className={BTN_PRIMARY}>
          查询
        </button>
        <span className="text-muted text-xs ml-auto">
          {loading ? "加载中…" : `共 ${data.total} 本`}
          {selectedDate && (
            <span className="ml-2 text-muted/70">快照 {selectedDate}</span>
          )}
        </span>
      </div>

      <div className={TABLE_WRAP}>
        <table className="w-full text-sm">
          <thead className="bg-ink/60 text-muted">
            <tr>
              {COLS.map((c) => (
                <th
                  key={c.key}
                  onClick={() => onSort(c.key)}
                  className="px-3 py-2 text-left cursor-pointer select-none hover:text-txt whitespace-nowrap"
                >
                  {c.label}
                  {sort === c.key ? (order === "asc" ? " ▲" : " ▼") : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((b: any, i: number) => (
              <tr key={i} className="border-t border-edge transition-colors hover:bg-ink/40">
                <td className="px-3 py-1.5 text-muted">{b.rank_pos}</td>
                <td className="px-3 py-1.5">
                  <div className="flex items-center gap-1.5">
                    <a
                      href={`/book/${b.book_id}`}
                      className="text-txt hover:text-accent"
                    >
                      {b.title}
                    </a>
                    {b.detail_url && (
                      <a
                        href={b.detail_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-muted text-xs"
                        title="平台原文"
                      >
                        ↗
                      </a>
                    )}
                  </div>
                </td>
                <td className="px-3 py-1.5 text-muted">{b.author}</td>
                <td className="px-3 py-1.5 text-muted whitespace-nowrap">
                  {CH[b.channel]}·{b.rank_type === 1 ? "新" : "读"}·{b.cat_name}
                </td>
                <td className="px-3 py-1.5 whitespace-nowrap">{fmt(b.readers)}</td>
                <td className="px-3 py-1.5 text-muted whitespace-nowrap">
                  {fmt(b.word_count)}
                </td>
                <td className="px-3 py-1.5 whitespace-nowrap">
                  {b.isComplete ? (
                    <span className="text-emerald-400">完结</span>
                  ) : (
                    <span className="text-amber-400">连载</span>
                  )}
                </td>
              </tr>
            ))}
            {data.rows.length === 0 && (
              <tr>
                <td colSpan={COLS.length} className="px-3 py-6 text-center text-muted">
                  无结果
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center gap-3 text-sm">
        <button
          disabled={page <= 1}
          onClick={() => {
            const p = page - 1;
            setPage(p);
            load(p);
          }}
          className={BTN_GHOST}
        >
          上一页
        </button>
        <span className="text-muted">
          {page} / {totalPages}
        </span>
        <button
          disabled={page >= totalPages}
          onClick={() => {
            const p = page + 1;
            setPage(p);
            load(p);
          }}
          className={BTN_GHOST}
        >
          下一页
        </button>
      </div>
    </div>
  );
}
