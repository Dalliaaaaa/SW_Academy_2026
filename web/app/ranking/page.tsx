"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Header from "@/components/Header";
import ProductCard from "@/components/ProductCard";
import { FilterChips, TargetChips, useFacets } from "@/components/ProductBrowser";
import { GRID, Skeleton } from "@/components/Section";
import { api } from "@/lib/api";
import type { Rec } from "@/lib/types";

const PAGE = 30;

/** 랭킹: 인기 순위를 상품 칸으로. 성분·대상으로 거르면 그 안에서의 순위. 사진 왼쪽 위에 순위. */
function Ranking() {
  const params = useSearchParams();
  const router = useRouter();
  const facets = useFacets();
  const ingredient = params.get("ingredient") ?? "";
  const target = params.get("target") ?? "";
  const [list, setList] = useState<Rec[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    let live = true;
    setList(null);
    setError(false);
    api
      .ranking(PAGE + 1, { ingredient, target })
      .then((r) => {
        if (!live) return;
        setList(r.slice(0, PAGE));
        setHasMore(r.length > PAGE);
      })
      .catch(() => {
        if (!live) return;
        setList([]);
        setError(true);
      });
    return () => {
      live = false;
    };
  }, [ingredient, target]);

  const go = (next: { ingredient?: string; target?: string }) => {
    const f = { ingredient, target, ...next };
    const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]);
    router.replace(q.size ? `/ranking?${q}` : "/ranking", { scroll: false });
  };
  const more = async () => {
    if (!list) return;
    setBusy(true);
    try {
      const r = await api.ranking(PAGE + 1, { ingredient, target }, list.length);
      setList([...list, ...r.slice(0, PAGE)]);
      setHasMore(r.length > PAGE);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto flex max-w-[1240px] flex-col gap-5 px-5 pb-40 pt-8 md:px-8">
      <div className="flex flex-col gap-1.5">
        <h1 className="text-[26px] font-extrabold tracking-[-0.035em]">랭킹</h1>
        <p className="text-[15px] text-muted">지금 많이 찾는 영양제 순위예요. 성분과 대상으로 좁혀 볼 수 있어요.</p>
      </div>
      {facets === null ? (
        <div className="h-10 animate-pulse rounded-xl bg-soft" />
      ) : (
        <div className="flex flex-col gap-3 border-b border-line pb-4">
          <FilterChips facets={facets.ingredients} value={ingredient} onChange={(id) => go({ ingredient: id })} />
          <TargetChips facets={facets.targets} value={target} onChange={(id) => go({ target: id })} />
        </div>
      )}
      {error && <p className="rounded-xl bg-warn-bg px-4 py-3 text-sm text-warn">랭킹을 불러오지 못했어요. 추천 서버(FastAPI)가 켜져 있는지 확인해 주세요.</p>}
      <div className={GRID}>
        {list === null ? (
          <Skeleton />
        ) : list.length === 0 && !error ? (
          <p className="col-span-full rounded-xl bg-panel px-5 py-10 text-center text-sm text-muted">이 조건에 맞는 상품이 없어요.</p>
        ) : (
          list.map((r, i) => <ProductCard key={r.item.id} item={r.item} notes={r.notes} rank={i + 1} />)
        )}
      </div>
      {hasMore && (
        <button type="button" disabled={busy} className="btn btn-line mx-auto w-full max-w-[320px]" onClick={more}>
          {busy ? "불러오는 중…" : "순위 더 보기"}
        </button>
      )}
    </main>
  );
}

export default function RankingPage() {
  return (
    <>
      <Header />
      <Suspense>
        <Ranking />
      </Suspense>
    </>
  );
}
