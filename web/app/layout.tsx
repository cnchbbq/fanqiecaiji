import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "番茄小说榜单情报台 · 作者向",
  description: "面向网文作者的番茄小说平台趋势与赛道机会分析",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen flex flex-col">
        <header className="border-b border-edge bg-panel sticky top-0 z-10">
          <div className="max-w-6xl mx-auto px-4 h-12 flex items-center justify-between">
            <a href="/" className="font-semibold text-txt">
              📊 番茄榜单情报台
            </a>
            <nav className="flex gap-3 text-sm">
              <a href="/" className="text-muted hover:text-txt">
                看板
              </a>
              <a href="/search" className="text-muted hover:text-txt">
                搜索
              </a>
              <a href="/subscriptions" className="text-muted hover:text-txt">
                订阅
              </a>
              <a href="/admin" className="text-muted hover:text-txt">
                管控
              </a>
            </nav>
          </div>
        </header>

        <div className="flex-1">{children}</div>

        <footer className="border-t border-edge mt-8">
          <div className="max-w-6xl mx-auto px-4 py-4 text-xs text-muted text-center leading-relaxed">
            数据来源：番茄小说公开榜单（fanqienovel.com/rank）· 仅供作者参考分析，与平台官方无关
            <br />
            每日快照采集 · 趋势与机会分析仅供参考
          </div>
        </footer>
      </body>
    </html>
  );
}
