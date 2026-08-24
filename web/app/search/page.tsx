import { getDb } from "@/lib/db";
import { allCats } from "@/lib/queries";
import BooksTable from "@/components/BooksTable";

export const dynamic = "force-dynamic";

export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const db = getDb();
  const cats = await allCats(db);
  const sp = await searchParams;
  const q = (sp.q ?? "").trim();
  return (
    <main className="max-w-6xl mx-auto px-4 py-6">
      <header className="mb-4">
        <h1 className="text-2xl font-bold text-txt">书籍搜索</h1>
        <p className="text-sm text-muted">
          按书名 / 作者检索，查看其在番茄榜单上的排名、在读、字数、状态与排名轨迹。
        </p>
      </header>
      <div className="bg-panel border border-edge rounded-xl p-4">
        {/* key=q：切换关键词时重挂载，保证表格用新 initialQ 重新查询 */}
        <BooksTable key={q} cats={cats} initialQ={q} />
      </div>
    </main>
  );
}
