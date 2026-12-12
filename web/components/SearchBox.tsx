"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { SearchIcon } from "./Icons";
import { askAgent } from "./AgentDock";

/** 일반 검색(상품명) / 자연어 검색(AI 도우미에게 묻기). */
export default function SearchBox({ compact = false, align = "center" }: { compact?: boolean; align?: "center" | "start" }) {
  const router = useRouter();
  const [mode, setMode] = useState<"ai" | "search">(compact ? "search" : "ai");
  const [q, setQ] = useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const text = q.trim();
    if (!text) return;
    if (mode === "ai") askAgent(text);
    else router.push(`/search?q=${encodeURIComponent(text)}`);
    setQ("");
  };

  if (compact) {
    return (
      <form onSubmit={submit} role="search">
        <label className="flex h-10 items-center gap-2 rounded-full border border-line-2 bg-white pl-4 pr-1 focus-within:border-brand">
          <span className="sr-only">상품 검색</span>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="상품·브랜드·성분 검색"
            className="min-w-0 flex-1 bg-transparent text-[14px] outline-none placeholder:text-muted"
          />
          <button type="submit" aria-label="검색" className="grid h-8 w-8 place-items-center rounded-full text-ink-2 hover:bg-soft hover:text-brand-ink">
            <SearchIcon size={18} strokeWidth={2} />
          </button>
        </label>
      </form>
    );
  }

  return (
    <form onSubmit={submit} role="search" className={`flex w-full flex-col gap-3 ${align === "start" ? "max-w-[520px]" : "max-w-[760px]"}`}>
      {/* <div className={`flex gap-1.5 rounded-full p-1 ${align === "start" ? "self-start bg-white/70" : "self-center bg-soft"}`}>
        {(
          [
            ["ai", "AI에게 묻기"],
            ["search", "상품 검색"],
          ] as const
        ).map(([m, label]) => (
          <button
            key={m}
            type="button"
            aria-pressed={mode === m}
            onClick={() => setMode(m)}
            className={`rounded-full px-4 py-2 text-sm ${mode === m ? "bg-white font-bold text-ink-strong shadow-sm" : "font-medium text-muted"}`}
          >
            {label}
          </button>
        ))}
      </div> */}
      <label className="flex items-center gap-3 rounded-[18px] border-2 border-brand bg-white py-2 pl-5 pr-2">
        <span className="sr-only">검색어</span>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={mode === "ai" ? "예) 요즘 눈이 건조해. 영양제 추천해줘" : "상품명, 브랜드, 성분"}
          className="h-11 min-w-0 flex-1 text-[17px] outline-none"
        />
        <button type="submit" aria-label="검색" className="grid h-12 w-12 place-items-center rounded-xl bg-brand text-white">
          <SearchIcon size={22} strokeWidth={2.2} />
        </button>
      </label>
    </form>
  );
}
