import { NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { getBook, getBookTrend } from "@/lib/queries";

export const dynamic = "force-dynamic";

export async function GET(
  _req: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const db = getDb();
  const book = await getBook(db, id);
  if (!book)
    return NextResponse.json({ ok: false, error: "not found" }, { status: 404 });
  const trend = await getBookTrend(db, id);
  return NextResponse.json({
    ok: true,
    book,
    trend,
    cachedAt: new Date().toISOString(),
  });
}
