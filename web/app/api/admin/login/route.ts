import { NextRequest, NextResponse } from "next/server";
import { createToken, ADMIN_COOKIE, ADMIN_MAX_AGE } from "@/lib/auth";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  const body = (await req.json().catch(() => ({}))) as { password?: string };
  const expected = process.env.ADMIN_PASSWORD;
  if (!expected || body.password !== expected) {
    return NextResponse.json(
      { ok: false, error: "密码错误" },
      { status: 401 }
    );
  }
  const token = createToken();
  const res = NextResponse.json({ ok: true });
  res.cookies.set(ADMIN_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: ADMIN_MAX_AGE,
  });
  return res;
}
