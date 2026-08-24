import { NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { listSubscriptions, computeSubscriptionChanges } from "@/lib/queries";

export const dynamic = "force-dynamic";

/**
 * 由 Vercel Cron 每日调用（建议排在 /api/cron/refresh 之后）。
 * 计算所有订阅相对上一日的今日变化，若配置了 SUBSCRIPTION_WEBHOOK_URL 则推送，
 * 否则仅返回报告 JSON（便于本地调试）。
 */
export async function GET() {
  const db = getDb();
  const subs = await listSubscriptions(db);
  const changes: any[] = [];
  for (const s of subs) {
    changes.push(await computeSubscriptionChanges(db, s));
  }
  const report = {
    type: "fanqie-rank-subscription-daily",
    generatedAt: new Date().toISOString(),
    subscriptionCount: subs.length,
    changes,
  };
  const url = process.env.SUBSCRIPTION_WEBHOOK_URL;
  if (!url) {
    return NextResponse.json({
      ok: true,
      sent: false,
      note: "未配置 SUBSCRIPTION_WEBHOOK_URL，仅返回报告（不推送）",
      report,
    });
  }
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(report),
    });
    return NextResponse.json({ ok: true, sent: true, status: r.status, report });
  } catch (e: any) {
    return NextResponse.json(
      { ok: true, sent: false, error: String(e?.message), report },
      { status: 200 }
    );
  }
}
