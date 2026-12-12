"use client";

import Link from "next/link";
import { useState } from "react";
import type { Item, Note } from "@/lib/types";
import { PillIcon } from "./Icons";

/** 아마존 가격 (달러). 예상가(같은 분류의 중간 가격)는 앞에 '약'을 붙인다. */
export function price(item: Item) {
  if (item.price_usd == null) return "가격 정보 없음";
  const s = `$${item.price_usd.toFixed(2)}`;
  return item.price_estimated ? `약 ${s}` : s;
}

/**
 * 상품 사진 (아마존 대표 이미지 주소, 서버 app/images.py). 주소가 없거나 못 불러오면 알약 그림.
 * size="full" 은 카드처럼 너비를 꽉 채운 정사각형, 숫자는 그 크기(px)의 정사각형.
 */
export function Thumb({ src, alt = "", size = "full", className = "", tone = "bg-white" }: { src?: string | null; alt?: string; size?: "full" | number; className?: string; tone?: string }) {
  const [broken, setBroken] = useState(false);
  const box = size === "full" ? `aspect-square w-full rounded-xl ${className}` : `flex-none rounded-[10px] ${className}`;
  const style = size === "full" ? undefined : { width: size, height: size };
  if (src && !broken) {
    return (
      // relative + absolute: 사진의 원래 크기와 상관없이 칸(정사각형) 안에 통째로 줄여 넣는다 (object-contain)
      <span className={`relative block overflow-hidden ${tone} ${box}`} style={style}>
        {/* eslint-disable-next-line @next/next/no-img-element -- 아마존 CDN 주소를 그대로 (next/image 최적화 서버 없이) */}
        <img src={src} alt={alt} loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)} className={`absolute inset-0 h-full w-full object-contain p-[6%] ${tone === "bg-white" ? "" : "mix-blend-multiply"}`} />
      </span>
    );
  }
  return (
    <span className={`grid place-items-center bg-tile text-[#7faf98] ${box}`} style={style} aria-hidden={!alt}>
      {size === "full" ? <PillIcon /> : size >= 56 ? <PillIcon size={Math.round(size * 0.45)} /> : null}
    </span>
  );
}

export function NoteTag({ note }: { note: Note }) {
  const cls =
    note.level === "warn" ? "bg-warn-bg text-warn" : note.level === "good" ? "bg-mint-2 text-brand-ink" : "bg-soft text-ink-2";
  return <span className={`self-start rounded-md px-2 py-1 text-xs font-bold ${cls}`}>{note.text}</span>;
}

/** ★ 4.5 (1,234) — 데이터셋(아마존) 리뷰 평점과 수 */
export function RatingLine({ item }: { item: Item }) {
  return (
    <span className="flex items-center gap-1 text-xs text-muted" aria-label={`평점 ${item.rating_avg} 리뷰 ${item.review_count}개`}>
      <span className="text-[#f0a020]" aria-hidden>★</span>
      <b className="text-ink-2">{item.rating_avg?.toFixed(1)}</b>
      <span>({item.review_count.toLocaleString("ko-KR")})</span>
    </span>
  );
}

export default function ProductCard({ item, notes = [], rank }: { item: Item; notes?: Note[]; rank?: number }) {
  const tag = notes.find((n) => n.kind === "reason") ?? notes[0];
  const warn = notes.find((n) => n.kind === "caution");
  return (
    <Link href={`/products/${item.id}`} className="group flex min-w-0 flex-col gap-2 text-ink">
      <span className="relative block overflow-hidden rounded-xl">
        <Thumb src={item.image} alt={item.name} tone="bg-[#f3f5f2]" className="transition-transform duration-300 group-hover:scale-[1.03]" />
        {rank != null && (
          <span
            aria-label={`${rank}위`}
            className={`absolute left-2.5 top-2.5 grid h-8 min-w-8 place-items-center rounded-full px-1.5 text-[14px] font-extrabold text-white shadow-[0_2px_6px_rgba(0,0,0,.18)] ${
              rank <= 3 ? "bg-brand" : "bg-slate"
            }`}
          >
            {rank}
          </span>
        )}
      </span>
      <span className="flex flex-col gap-1.5 px-0.5 pt-1.5">
        {tag && <NoteTag note={tag} />}
        {warn && warn !== tag && <NoteTag note={warn} />}
        <span className="text-[13px] text-muted">
          {item.brand ?? "브랜드 정보 없음"}
          {item.main ? ` · 주성분 ${item.main.name}` : ""}
        </span>
        <span className="line-clamp-2 text-[15px] font-medium leading-snug group-hover:underline">{item.name}</span>
        <span className="text-[17px] font-extrabold tracking-tight">{price(item)}</span>
        {item.review_count > 0 && <RatingLine item={item} />}
      </span>
    </Link>
  );
}
