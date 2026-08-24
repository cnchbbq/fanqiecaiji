import { createHmac, timingSafeEqual } from "crypto";
import { cookies } from "next/headers";

export const ADMIN_COOKIE = "fanqie_admin";
// 服务端会话有效期（秒）。默认 12 小时。
export const ADMIN_MAX_AGE = 60 * 60 * 12;
const SECRET = process.env.ADMIN_SECRET || "dev-only-change-me-secret";

function sign(payloadB64: string): string {
  return createHmac("sha256", SECRET).update(payloadB64).digest("base64url");
}

export function createToken(): string {
  const exp = Math.floor(Date.now() / 1000) + ADMIN_MAX_AGE;
  const payload = Buffer.from(JSON.stringify({ exp })).toString("base64url");
  return `${payload}.${sign(payload)}`;
}

export function verifyToken(token?: string | null): boolean {
  if (!token) return false;
  const [p, s] = token.split(".");
  if (!p || !s) return false;
  let expected: string;
  try {
    expected = sign(p);
  } catch {
    return false;
  }
  const a = Buffer.from(s);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) return false;
  try {
    const payload = JSON.parse(Buffer.from(p, "base64url").toString());
    return typeof payload.exp === "number" && payload.exp > Date.now() / 1000;
  } catch {
    return false;
  }
}

/** 仅可在服务端（Route Handler / Server Component）调用 */
export async function isAuthed(): Promise<boolean> {
  const c = (await cookies()).get(ADMIN_COOKIE);
  return verifyToken(c?.value);
}
