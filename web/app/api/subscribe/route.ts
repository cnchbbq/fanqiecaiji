import { NextResponse } from "next/server";
import { getDb } from "@/lib/db";
import { listSubscriptions, addSubscription, removeSubscription } from "@/lib/queries";

export const dynamic = "force-dynamic";

export async function GET() {
  const db = getDb();
  const subs = await listSubscriptions(db);
  return NextResponse.json({ ok: true, subs });
}

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  if (!body || !body.kind || !body.target) {
    return NextResponse.json(
      { ok: false, error: "缺少 kind / target" },
      { status: 400 }
    );
  }
  if (body.kind !== "track" && body.kind !== "book") {
    return NextResponse.json(
      { ok: false, error: "kind 必须是 track 或 book" },
      { status: 400 }
    );
  }
  const db = getDb();
  const sub = await addSubscription(db, body.kind, String(body.target), String(body.note || ""));
  return NextResponse.json({ ok: true, sub });
}

export async function DELETE(req: Request) {
  const id = new URL(req.url).searchParams.get("id");
  if (!id) {
    return NextResponse.json({ ok: false, error: "缺少 id" }, { status: 400 });
  }
  const db = getDb();
  await removeSubscription(db, Number(id));
  return NextResponse.json({ ok: true });
}
