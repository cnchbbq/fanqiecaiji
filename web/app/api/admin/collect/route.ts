import { NextRequest, NextResponse } from "next/server";
import { spawn } from "child_process";
import path from "path";
import { isAuthed } from "@/lib/auth";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  if (!(await isAuthed())) {
    return NextResponse.json({ ok: false, error: "未授权" }, { status: 401 });
  }
  if (process.env.ALLOW_COLLECT_ON_SERVER !== "1") {
    return NextResponse.json(
      {
        ok: false,
        error:
          "当前环境未启用服务端采集。请在自托管环境设置 ALLOW_COLLECT_ON_SERVER=1，或在本机运行采集后执行 scripts/sync_to_turso.py 同步到云端。",
      },
      { status: 501 }
    );
  }
  const root = path.resolve(process.cwd(), "..");
  const py = process.env.COLLECT_PYTHON || "python";
  // 后台异步执行，不阻塞请求
  spawn(py, ["src/pipeline.py"], { cwd: root, detached: true, stdio: "ignore" }).unref();
  spawn(py, ["src/report.py"], { cwd: root, detached: true, stdio: "ignore" }).unref();
  return NextResponse.json({ ok: true, message: "已触发采集任务（后台运行）" });
}
