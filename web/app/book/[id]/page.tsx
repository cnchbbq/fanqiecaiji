import { getDb } from "@/lib/db";
import { getBook, getBookTrend } from "@/lib/queries";
import { fmt } from "@/lib/format";
import { CARD } from "@/lib/ui";
import BookTrendChart from "@/components/BookTrendChart";
import { CH } from "@/lib/queries";

export const dynamic = "force-dynamic";

export default async function BookPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const db = getDb();
  const book = await getBook(db, id);
  if (!book) {
    return (
      <main className="max-w-5xl mx-auto px-4 py-10 text-center">
        <p className="text-txt text-lg">未找到该书（book_id={id}）</p>
        <p className="text-muted text-sm mt-2">
          可能尚未进入榜单，或数据尚未采集。
        </p>
        <a href="/search" className="text-accent text-sm underline">
          去搜索页 →
        </a>
      </main>
    );
  }
  const trend = await getBookTrend(db, id);

  // 最新一日出现的榜单（取 appearances 中最新 crawl_date）
  const latestDate = trend.points.length
    ? trend.points[trend.points.length - 1].date
    : book.appearances[0]?.crawl_date || "";
  const latestAppearances = book.appearances
    .filter((a) => a.crawl_date === latestDate)
    .sort((a, b) => a.rank_pos - b.rank_pos);

  return (
    <main className="max-w-5xl mx-auto px-4 py-6 space-y-5">
      {/* 信息卡 */}
      <section className={CARD + " p-5"}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-txt">{book.title}</h1>
            <p className="text-muted text-sm mt-1">
              作者：{book.author || "—"}　·
              <span
                className={book.isComplete ? "text-emerald-400" : "text-amber-400"}
              >
                {book.isComplete ? " 完结" : " 连载"}
              </span>
            </p>
          </div>
          {book.appearances[0]?.crawl_date && (
            <span className="text-xs text-muted border border-edge rounded px-2 py-1">
              {book.appearances.length} 条上榜记录 · 最新 {latestDate}
            </span>
          )}
        </div>
      </section>

      {/* 排名轨迹 */}
      <section className={CARD + " p-5"}>
        <h2 className="text-lg font-semibold text-txt mb-1">排名轨迹</h2>
        <p className="text-xs text-muted mb-3">
          {trend.multi
            ? "按采集日聚合：最好排名（越小越好，紫线）与在读（青线）随日期变化。"
            : "当前仅 1 日快照，趋势线待每日采集累积后自动绘制。"}
        </p>
        <BookTrendChart points={trend.points} />
      </section>

      {/* 最新一日所在榜单 */}
      <section className={CARD + " p-5"}>
        <h2 className="text-lg font-semibold text-txt mb-3">
          最新一日所在榜单（{latestDate}）
        </h2>
        <div className="overflow-x-auto border border-edge rounded-lg">
          <table className="w-full text-sm">
            <thead className="bg-ink/60 text-muted">
              <tr>
                <th className="px-3 py-2 text-left">排名</th>
                <th className="px-3 py-2 text-left">榜单</th>
                <th className="px-3 py-2 text-left">在读</th>
                <th className="px-3 py-2 text-left">字数</th>
              </tr>
            </thead>
            <tbody>
              {latestAppearances.map((a, i) => (
                <tr key={i} className="border-t border-edge transition-colors hover:bg-ink/40">
                  <td className="px-3 py-1.5 text-muted">{a.rank_pos}</td>
                  <td className="px-3 py-1.5">
                    {CH[a.channel]}·{a.rank_type === 1 ? "新书榜" : "阅读榜"}·
                    {a.cat_name}
                  </td>
                  <td className="px-3 py-1.5 whitespace-nowrap">{fmt(a.readers)}</td>
                  <td className="px-3 py-1.5 text-muted whitespace-nowrap">
                    {fmt(a.word_count)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <a href="/search" className="text-accent text-sm underline">
        ← 返回搜索
      </a>
    </main>
  );
}
