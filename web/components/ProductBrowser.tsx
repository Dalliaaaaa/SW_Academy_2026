"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Facet, Facets, Item, SortId } from "@/lib/types";
import ProductCard from "./ProductCard";
import { GRID, Skeleton } from "./Section";

/** 성분 칩 앞 동그라미 글자·색. 목록에 없는 성분은 이름 첫 글자 + 차례대로 고른 색. */
const BADGE: Record<string, string> = {
  vitamin_d: "D", vitamin_c: "C", vitamin_b12: "B12", vitamin_a: "A", vitamin_e: "E", vitamin_k: "K",
  magnesium: "Mg", zinc: "Zn", calcium: "Ca", iron: "Fe", omega_3: "Ω", probiotics: "Pb", lutein: "Lu", collagen: "Co",
  milk_thistle: "Ms", folate: "Fo", biotin: "Bi", selenium: "Se",
};
const TONES = [
  ["#f8e3a3", "#6e4a00"], ["#d9dcf3", "#3b3f8f"], ["#ffd9cb", "#9b3b28"], ["#d8ecdf", "#2f6a4d"],
  ["#e6dcf4", "#6d4aa8"], ["#f6e0cf", "#8a4a22"], ["#dde6ec", "#3f5c70"], ["#f2e6c6", "#6e5530"],
];
export const badgeOf = (f: Facet, i: number) => {
  const [bg, fg] = TONES[i % TONES.length];
  return { text: BADGE[f.id] ?? f.name.slice(0, 1), bg, fg };
};

export const SORTS: { id: SortId; label: string }[] = [
  { id: "popular", label: "인기순" },
  { id: "reviews", label: "리뷰 많은 순" },
  { id: "rating", label: "평점 높은 순" },
  { id: "price_low", label: "낮은 가격 순" },
  { id: "price_high", label: "높은 가격 순" },
];

/** 필터 목록(상품이 있는 성분·대상)을 한 번만 받아 여러 화면이 같이 쓴다 */
let facetsOnce: Promise<Facets> | null = null;
export function useFacets() {
  const [f, setF] = useState<Facets | null>(null);
  useEffect(() => {
    facetsOnce ??= api.facets().catch((e) => {
      facetsOnce = null;
      throw e;
    });
    facetsOnce.then(setF).catch(() => setF({ ingredients: [], targets: [] }));
  }, []);
  return f;
}

/** 성분 칩 한 줄 (가로로 넘겨 본다). 상품이 있는 성분만 온다. */
export function FilterChips({ facets, value, onChange, max = 14 }: { facets: Facet[]; value: string; onChange: (id: string) => void; max?: number }) {
  const list = facets.slice(0, max);
  if (value && !list.some((f) => f.id === value)) {
    const chosen = facets.find((f) => f.id === value);
    if (chosen) list.push(chosen);
  }
  return (
    <div role="group" aria-label="성분으로 거르기" className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none] md:mx-0 md:px-0">
      {[{ id: "", name: "전체", count: 0 } as Facet, ...list].map((f, i) => {
        const on = f.id === value;
        const b = f.id ? badgeOf(f, i - 1) : { text: "All", bg: "#e2efe7", fg: "#2f6a4d" };
        return (
          <button
            key={f.id || "all"}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(f.id)}
            className={`flex h-10 flex-none items-center gap-2 rounded-xl border pl-1 pr-3.5 text-[14px] transition-colors ${
              on ? "border-slate bg-slate font-bold text-white" : "border-line-2 bg-white text-ink hover:border-[#b9c4be]"
            }`}
          >
            <span className="grid h-8 min-w-8 place-items-center rounded-[9px] px-1 text-[11px] font-extrabold" style={{ background: b.bg, color: b.fg }}>
              {b.text}
            </span>
            {f.name}
          </button>
        );
      })}
    </div>
  );
}

/** 대상 칩 (성인·여성·어린이…): 데이터에 있는 대상만 */
export function TargetChips({ facets, value, onChange }: { facets: Facet[]; value: string; onChange: (id: string) => void }) {
  if (!facets.length) return null;
  return (
    <div role="group" aria-label="대상으로 거르기" className="-mx-5 flex gap-1.5 overflow-x-auto px-5 [scrollbar-width:none] md:mx-0 md:px-0">
      {[{ id: "", name: "전체 대상", count: 0 }, ...facets].map((f) => {
        const on = f.id === value;
        return (
          <button
            key={f.id || "all"}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(f.id)}
            className={`h-9 flex-none rounded-full border px-3.5 text-[13.5px] ${on ? "border-brand bg-mint font-bold text-brand-ink" : "border-line-2 bg-white text-ink-2 hover:border-[#b9c4be]"}`}
          >
            {f.name}
          </button>
        );
      })}
    </div>
  );
}

/**
 * 성분 필터 + 정렬 + 상품 격자. 정렬은 서버가 전체 상품 기준으로 한다.
 * - home: 10개만, 오른쪽 위 '전체보기'로 같은 필터의 전체 상품 화면으로
 * - full: 필터에 맞는 상품 전부를 '더 보기'로 이어서
 */
export default function ProductBrowser({
  mode = "full",
  initial = {},
  onChange,
}: {
  mode?: "home" | "full";
  initial?: { ingredient?: string; sort?: SortId };
  onChange?: (f: { ingredient: string; sort: SortId }) => void;
}) {
  const facets = useFacets();
  const pageSize = mode === "home" ? 10 : 30;
  const [ingredient, setIngredient] = useState(initial.ingredient ?? "");
  const [sort, setSort] = useState<SortId>(initial.sort ?? "popular");
  const [items, setItems] = useState<Item[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    setIngredient(initial.ingredient ?? "");
    setSort(initial.sort ?? "popular");
  }, [initial.ingredient, initial.sort]);

  useEffect(() => {
    let live = true;
    setItems(null);
    setError(false);
    api
      .items({ ingredient, sort }, 0, pageSize + 1)
      .then((r) => {
        if (!live) return;
        setItems(r.slice(0, pageSize));
        setHasMore(r.length > pageSize);
      })
      .catch(() => {
        if (!live) return;
        setItems([]);
        setError(true);
      });
    return () => {
      live = false;
    };
  }, [ingredient, sort, pageSize]);

  const more = async () => {
    if (!items) return;
    setBusy(true);
    try {
      const r = await api.items({ ingredient, sort }, items.length, pageSize + 1);
      setItems([...items, ...r.slice(0, pageSize)]);
      setHasMore(r.length > pageSize);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const change = (next: { ingredient?: string; sort?: SortId }) => {
    const f = { ingredient: next.ingredient ?? ingredient, sort: next.sort ?? sort };
    setIngredient(f.ingredient);
    setSort(f.sort);
    onChange?.(f);
  };
  const chosen = facets?.ingredients.find((f) => f.id === ingredient);
  const total = ingredient ? chosen?.count : undefined;
  const allHref = `/products?${new URLSearchParams({ ...(ingredient ? { ingredient } : {}), ...(sort !== "popular" ? { sort } : {}) })}`;

  return (
    <div className="flex flex-col gap-5">
      {facets === null ? <div className="h-10 animate-pulse rounded-xl bg-soft" /> : <FilterChips facets={facets.ingredients} value={ingredient} onChange={(id) => change({ ingredient: id })} />}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
        <p className="text-[14px] text-muted">
          <b className="text-ink-strong">{chosen?.name ?? "전체"}</b> 상품{total != null ? ` ${total.toLocaleString("ko-KR")}개` : ""}
        </p>
        <div className="flex flex-wrap items-center gap-x-1">
          <div role="group" aria-label="정렬" className="flex flex-wrap gap-x-1 text-[13.5px]">
            {SORTS.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-pressed={sort === s.id}
                onClick={() => change({ sort: s.id })}
                className={`rounded-md px-2 py-1 ${sort === s.id ? "font-bold text-ink-strong" : "text-muted hover:text-ink-strong"}`}
              >
                {s.label}
              </button>
            ))}
          </div>
          {mode === "home" && (
            <Link href={allHref} className="ml-2 rounded-md px-2 py-1 text-[13.5px] font-bold text-brand-ink">
              전체보기 ›
            </Link>
          )}
        </div>
      </div>
      {error && <p className="rounded-xl bg-warn-bg px-4 py-3 text-sm text-warn">상품을 불러오지 못했어요. 추천 서버(FastAPI)가 켜져 있는지 확인해 주세요.</p>}
      <div className={GRID}>
        {items === null ? (
          <Skeleton />
        ) : items.length === 0 && !error ? (
          <p className="col-span-full rounded-xl bg-panel px-5 py-10 text-center text-sm text-muted">이 조건에 맞는 상품이 없어요.</p>
        ) : (
          items.map((it) => <ProductCard key={it.id} item={it} />)
        )}
      </div>
      {mode === "full" && hasMore && (
        <button type="button" disabled={busy} className="btn btn-line mx-auto w-full max-w-[320px]" onClick={more}>
          {busy ? "불러오는 중…" : "상품 더 보기"}
        </button>
      )}
    </div>
  );
}
