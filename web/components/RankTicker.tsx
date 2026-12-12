"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { Item } from "@/lib/types";
import { ChevronDown } from "./Icons";

/** 식약처 원료명이 긴 것만 짧게 (필터 칩과 같은 이름) */
const SHORT: Record<string, string> = { omega_3: "오메가3", probiotics: "유산균", iron: "철분", milk_thistle: "밀크씨슬", coq10: "코엔자임Q10" };

/** 랭킹 TOP 10을 한 번만 받아 화면을 옮겨도 같이 쓴다 */
let once: Promise<Item[]> | null = null;
const load = () =>
  (once ??= api
    .ranking(10)
    .then((r) => r.map((x) => x.item))
    .catch((e) => {
      once = null;
      throw e;
    }));

/**
 * 헤더 안 실시간 인기 순위 한 줄. 3초마다 1위부터 10위까지 위로 넘어가고,
 * 누르면 TOP 10이 펼쳐진다. 마우스를 올리거나 펼친 동안은 멈춘다.
 */
export default function RankTicker() {
  const [items, setItems] = useState<Item[]>([]);
  const [i, setI] = useState(0);
  const [open, setOpen] = useState(false);
  const [hover, setHover] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    load().then(setItems).catch(() => {});
  }, []);

  useEffect(() => {
    if (items.length < 2 || open || hover) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const t = setInterval(() => setI((v) => (v + 1) % items.length), 3000);
    return () => clearInterval(t);
  }, [items.length, open, hover]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  if (!items.length) return null;
  const name = (it: Item) => (it.main ? (it.main.id && SHORT[it.main.id]) || it.main.name : it.name);

  return (
    <div ref={box} className="relative" onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
      <button
        type="button"
        aria-expanded={open}
        aria-label="많이 찾는 영양제 순위 보기"
        onClick={() => setOpen((v) => !v)}
        className="flex h-10 w-[168px] items-center gap-1.5 rounded-full px-3 text-[13.5px] text-ink-2 hover:bg-soft"
      >
        <span className="flex-none text-[12px] font-bold text-accent">인기</span>
        <span className="relative h-5 min-w-0 flex-1 overflow-hidden" aria-live="off">
          {items.map((it, k) => (
            <span
              key={it.id}
              className="absolute inset-x-0 flex items-center gap-2 transition-[transform,opacity] duration-500"
              style={{ transform: `translateY(${(k - i) * 100}%)`, opacity: k === i ? 1 : 0 }}
              aria-hidden={k !== i}
            >
              <b className="w-4 flex-none text-center text-brand-ink">{k + 1}</b>
              <span className="truncate text-left">{name(it)}</span>
            </span>
          ))}
        </span>
        <ChevronDown size={15} className={`flex-none text-muted transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div className="absolute right-0 top-[calc(100%+8px)] z-50 w-[300px] rounded-2xl border border-line bg-white p-2 shadow-[0_18px_40px_-18px_rgba(20,40,30,.35)]">
          <p className="px-3 pb-1.5 pt-2 text-[12.5px] text-muted">지금 많이 찾는 영양제</p>
          <ol>
            {items.map((it, k) => (
              <li key={it.id}>
                <Link
                  href={`/products/${it.id}`}
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-3 rounded-lg px-3 py-2 text-[14px] hover:bg-soft"
                >
                  <b className={`w-4 flex-none text-center ${k < 3 ? "text-brand-ink" : "text-muted"}`}>{k + 1}</b>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">{name(it)}</span>
                    <span className="block truncate text-[12px] text-muted">{it.brand ? `${it.brand} · ` : ""}{it.name}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ol>
          <Link href="/ranking" onClick={() => setOpen(false)} className="mt-1 block border-t border-line px-3 pb-1.5 pt-2.5 text-center text-[13px] font-bold text-brand-ink">
            랭킹 전체 보기 ›
          </Link>
        </div>
      )}
    </div>
  );
}
