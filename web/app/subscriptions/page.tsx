"use client";
import { useEffect, useState } from "react";
import { BTN_GHOST, BTN_PRIMARY, CARD, INPUT, SELECT } from "@/lib/ui";

interface Sub {
  id: number;
  kind: "track" | "book";
  target: string;
  note: string;
  created_at: string;
}

export default function SubscriptionsPage() {
  const [subs, setSubs] = useState<Sub[]>([]);
  const [kind, setKind] = useState<"track" | "book">("track");
  const [target, setTarget] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  const [report, setReport] = useState<any>(null);

  const load = async () => {
    const r = await fetch("/api/subscribe");
    const j = await r.json();
    setSubs(j.subs || []);
  };
  useEffect(() => {
    load();
  }, []);

  const add = async () => {
    setMsg("");
    if (!target.trim()) {
      setMsg("请填写 分类名 或 book_id");
      return;
    }
    const r = await fetch("/api/subscribe", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ kind, target: target.trim(), note: note.trim() }),
    });
    const j = await r.json();
    if (!j.ok) {
      setMsg("添加失败：" + j.error);
      return;
    }
    setTarget("");
    setNote("");
    await load();
  };

  const del = async (id: number) => {
    await fetch("/api/subscribe?id=" + id, { method: "DELETE" });
    await load();
  };

  const testNotify = async () => {
    setMsg("正在计算今日变化…");
    const r = await fetch("/api/cron/notify");
    const j = await r.json();
    setReport(j);
    setMsg(
      j.sent ? "已推送" : "未推送：" + (j.note || j.error || "")
    );
  };

  return (
    <main className="max-w-4xl mx-auto px-4 py-6 space-y-5">
      <header>
        <h1 className="text-2xl font-bold text-txt">赛道 / 单书订阅</h1>
        <p className="text-sm text-muted mt-1">
          关注某赛道或某本书，每日采集后自动计算排名/在读变化并推送（需配置 SUBSCRIPTION_WEBHOOK_URL）。
        </p>
      </header>

      {/* 添加表单 */}
      <section className={CARD + " p-4 space-y-3"}>
        <div className="flex flex-wrap gap-2 items-center">
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as "track" | "book")}
            className={SELECT}
          >
            <option value="track">赛道（分类名）</option>
            <option value="book">单书（book_id）</option>
          </select>
          <input
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            placeholder={kind === "track" ? "如：古风世情" : "如：7591874747919518745"}
            className={INPUT + " flex-1 min-w-[200px]"}
          />
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="备注（可选，如：古言重点赛道）"
            className={INPUT + " flex-1 min-w-[160px]"}
          />
          <button onClick={add} className={BTN_PRIMARY}>
            关注
          </button>
        </div>
        {msg && <p className="text-xs text-amber-400">{msg}</p>}
      </section>

      {/* 列表 */}
      <section className={CARD + " p-4"}>
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold text-txt">
            已关注（{subs.length}）
          </h2>
          <button onClick={testNotify} className={BTN_GHOST}>
            测试今日变化推送
          </button>
        </div>
        {subs.length === 0 ? (
          <p className="text-sm text-muted">暂无订阅。</p>
        ) : (
          <div className="divide-y divide-edge">
            {subs.map((s) => (
              <div
                key={s.id}
                className="py-2 flex items-center justify-between gap-3"
              >
                <div className="text-sm">
                  <span className="text-muted">
                    {s.kind === "track" ? "赛道" : "单书"}
                  </span>{" "}
                  <span className="text-txt font-medium">{s.target}</span>
                  {s.note && (
                    <span className="text-muted text-xs">（{s.note}）</span>
                  )}
                </div>
                <button
                  onClick={() => del(s.id)}
                  className="text-xs text-red-400 hover:underline underline-offset-2"
                >
                  取消关注
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 报告 */}
      {report && (
        <section className={CARD + " p-4"}>
          <h2 className="text-lg font-semibold text-txt mb-2">今日变化报告</h2>
          <pre className="text-xs text-muted overflow-auto max-h-80 bg-ink border border-edge rounded-lg p-3">
            {JSON.stringify(report.report?.changes || report, null, 2)}
          </pre>
        </section>
      )}
    </main>
  );
}
