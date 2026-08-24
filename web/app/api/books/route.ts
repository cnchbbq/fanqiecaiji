import { NextRequest, NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { searchBooks } from "@/lib/queries";

export async function GET(req: NextRequest) {
  const db = getDb();
  const sp = req.nextUrl.searchParams;
  const num = (k: string) => {
    const v = sp.get(k);
    return v === null || v === "" ? undefined : Number(v);
  };
  const data = await searchBooks(db, {
    q: sp.get("q") || undefined,
    channel: num("channel"),
    rankType: num("rankType"),
    cat: sp.get("cat") || undefined,
    sort: sp.get("sort") || undefined,
    order: (sp.get("order") as "asc" | "desc") || undefined,
    page: num("page") ?? 1,
    pageSize: num("pageSize") ?? 50,
    date: sp.get("date") || undefined,
  });
  return NextResponse.json(data, {
    headers: { "Cache-Control": "s-maxage=120, stale-while-revalidate=300" },
  });
}
