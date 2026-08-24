import { NextResponse } from "next/server";
import { revalidatePath } from "next/cache";

export const dynamic = "force-dynamic";

// 由 Vercel Cron 每日 15:30 调用，刷新 ISR 缓存（实际采集在用户主机完成并同步 Turso）。
export async function GET() {
  revalidatePath("/", "layout");
  revalidatePath("/search", "layout");
  return NextResponse.json({ ok: true, ts: Date.now() });
}
