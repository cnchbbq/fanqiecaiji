import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";
import { getDb, latestDate, allDates } from "@/lib/db";
import { isAuthed } from "@/lib/auth";

export const dynamic = "force-dynamic";

export async function GET() {
  if (!(await isAuthed())) {
    return NextResponse.json({ ok: false, error: "未授权" }, { status: 401 });
  }
  const db = getDb();
  const date = await latestDate(db);
  const dates = await allDates(db);
  const c = await db.execute({
    sql: "SELECT COUNT(*) AS n FROM rank_daily WHERE crawl_date=?",
    args: [date],
  });
  const books = Number((c.rows[0] as any)?.n) || 0;

  const logPath = path.resolve(process.cwd(), "..", "logs", "daily.log");
  let log = "";
  if (fs.existsSync(logPath)) {
    const lines = fs.readFileSync(logPath, "utf8").trim().split("\n");
    log = lines.slice(-40).join("\n");
  }
  return NextResponse.json({
    ok: true,
    date,
    dates,
    books,
    log,
    allowCollect: process.env.ALLOW_COLLECT_ON_SERVER === "1",
  });
}
