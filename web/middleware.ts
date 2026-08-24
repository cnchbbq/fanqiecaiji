import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const WINDOW_MS = 60_000;
const MAX_PER_WINDOW = 120; // 每 IP 每分钟最多 120 次 API 请求
const hits = new Map<string, { count: number; ts: number }>();

// 轻量限流：基于内存计数，适合中小流量。
// 注意：Serverless 多实例下计数不共享；更高要求请改用 Redis / Upstash。
export function middleware(req: NextRequest) {
  const ip =
    req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || "local";
  const key = `${ip}:${req.nextUrl.pathname}`;
  const now = Date.now();
  const rec = hits.get(key);
  if (!rec || now - rec.ts > WINDOW_MS) {
    hits.set(key, { count: 1, ts: now });
  } else {
    rec.count++;
    if (rec.count > MAX_PER_WINDOW) {
      return new NextResponse("Too many requests", { status: 429 });
    }
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/api/:path*"],
};
