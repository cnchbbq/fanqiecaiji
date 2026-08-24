"use client";
import { useEffect, useState } from "react";
import { BTN_GHOST, BTN_PRIMARY, CARD, INPUT } from "@/lib/ui";

interface Status {
  ok: boolean;
  date?: string;
  dates?: string[];
  books?: number;
  log?: string;
  allowCollect?: boolean;
  error?: string;
}

export default function AdminPage() {
  const [status, setStatus] = useState<Status | null>(null);
  const [pwd, setPwd] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const loadStatus = async () => {
    setBusy(true);
    const r = await fetch("/api/admin/status", { cache: "no-store" });
    const j = await r.json();
    setStatus(j);
    setBusy(false);
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const login = async () => {
    setBusy(true);
    const r = await fetch("/api/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: pwd }),
    });
    const j = await r.json();
    setBusy(false);
    if (j.ok) {
      setPwd("");
      loadStatus();
    } else {
      setMsg(j.error || "登录失败");
    }
  };

  const logout = async () => {
    await fetch("/api/admin/logout", { method: "POST" });
    setStatus({ ok: false });
  };

  const trigger = async () => {
    setBusy(true);
    setMsg("");
    const r = await fetch("/api/admin/collect", { method: "POST" });
    const j = await r.json();
    setBusy(false);
    setMsg(j.message || j.error || "已提交");
    if (j.ok) setTimeout(loadStatus, 1500);
  };

  if (!status || status.ok === false) {
    // 未登录
    if (status && status.error && status.error !== "未授权") {
      // 已登录态但其他错误
    }
    return (
      <main className="max-w-md mx-auto px-4 py-16">
        <h1 className="text-2xl font-bold text-txt mb-4">管控后台 · 登录</h1>
        <input
          type="password"
          value={pwd}
          onChange={(e) => setPwd(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && login()}
          placeholder="管理员密码"
          className={INPUT + " w-full mb-3"}
        />
        <button
          onClick={login}
          disabled={busy}
          className={BTN_PRIMARY + " w-full py-2"}
        >
          {busy ? "请稍候" : "登录"}
        </button>
        {msg && <p className="text-red-400 text-sm mt-3">{msg}</p>}
        {status?.error === "未授权" && (
          <p className="text-muted text-xs mt-3">
            需要密码访问。请在环境变量 ADMIN_PASSWORD 中设置。
          </p>
        )}
      </main>
    );
  }

  return (
    <main className="max-w-4xl mx-auto px-4 py-6 space-y-5">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-txt">管控后台</h1>
        <button onClick={logout} className={BTN_GHOST}>
          退出登录
        </button>
      </header>

      <section className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Stat label="最新快照" value={status.date || "-"} />
        <Stat label="当日书目" value={String(status.books ?? 0)} />
        <Stat label="累计日期" value={String((status.dates || []).length)} />
        <Stat
          label="服务端采集"
          value={status.allowCollect ? "已启用" : "未启用"}
        />
      </section>

      <section className={CARD + " p-4"}>
        <h2 className="text-sm font-semibold text-txt mb-2">数据维护</h2>
        <p className="text-xs text-muted mb-3">
          采集由本机自动化每日 15:30 完成并同步 Turso；下方按钮仅在自托管/本机
          运行时可用（需 ALLOW_COLLECT_ON_SERVER=1）。
        </p>
        <button
          onClick={trigger}
          disabled={busy || !status.allowCollect}
          className={BTN_PRIMARY}
        >
          {busy ? "处理中…" : "触发采集 + 刷新看板"}
        </button>
        {msg && <p className="text-emerald-400 text-xs mt-2">{msg}</p>}
      </section>

      <section className={CARD + " p-4"}>
        <h2 className="text-sm font-semibold text-txt mb-2">
          采集日志（logs/daily.log 末尾）
        </h2>
        <pre className="text-[11px] text-muted whitespace-pre-wrap max-h-80 overflow-auto bg-ink border border-edge rounded-lg p-3">
          {status.log || "（暂无日志）"}
        </pre>
      </section>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className={CARD + " p-3"}>
      <div className="text-xs text-muted">{label}</div>
      <div className="text-lg font-bold text-txt mt-1">{value}</div>
    </div>
  );
}
