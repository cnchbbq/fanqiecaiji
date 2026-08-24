import { NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { getTitles } from "@/lib/titles";

export async function GET() {
  const db = getDb();
  const data = await getTitles(db);
  return NextResponse.json(data, {
    headers: { "Cache-Control": "s-maxage=300, stale-while-revalidate=600" },
  });
}
