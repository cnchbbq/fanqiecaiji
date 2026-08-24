"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";

/**
 * 首页右上角真搜索框：输入书名/作者，回车（或点「搜索」）跳转 /search?q=关键词。
 * 空关键词时仅进入搜索页。
 */
export default function SearchBox() {
  const router = useRouter();
  const [kw, setKw] = useState("");

  const go = () => {
    const k = kw.trim();
    router.push(k ? "/search?q=" + encodeURIComponent(k) : "/search");
  };

  return (
    <div className="flex items-center gap-2 w-56 sm:w-64 bg-panel border border-edge rounded-full px-3.5 py-1.5 text-sm focus-within:border-accent transition-colors">
      <svg
        className="w-4 h-4 shrink-0 text-muted"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-3.5-3.5" />
      </svg>
      <input
        value={kw}
        onChange={(e) => setKw(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") go();
        }}
        placeholder="搜索书名 / 作者…"
        aria-label="搜索书名或作者"
        className="flex-1 min-w-0 bg-transparent outline-none text-txt placeholder:text-muted"
      />
      {kw.trim() && (
        <button
          onClick={go}
          className="shrink-0 text-xs font-medium text-accent hover:underline"
        >
          搜索
        </button>
      )}
    </div>
  );
}
