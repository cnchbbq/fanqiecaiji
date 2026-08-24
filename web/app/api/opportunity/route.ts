import { NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { getOpportunity } from "@/lib/queries";

export async function GET() {
  const db = getDb();
  const data = await getOpportunity(db);
  return NextResponse.json(data, {
    headers: { "Cache-Control": "s-maxage=300, stale-while-revalidate=600" },
  });
}
