"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Header from "@/components/Header";
import ProductCard from "@/components/ProductCard";
import { api } from "@/lib/api";
import type { Item } from "@/lib/types";

function Results() {
  const q = useSearchParams().get("q") ?? "";
  const [items, setItems] = useState<Item[] | null>(null);
  useEffect(() => {
    setItems(null);
    api.search(q, 40).then(setItems).catch(() => setItems([]));
  }, [q]);
  return (
    <main className="mx-auto flex max-w-[1240px] flex-col gap-5 px-5 pb-32 pt-10 md:px-8">
      <h1 className="text-2xl font-extrabold">‘{q}’ 검색 결과 {items && <span className="text-brand">{items.length}</span>}</h1>
      {items?.length === 0 && <p className="text-muted">찾는 상품이 없어요. 성분 이름(예: 루테인, magnesium)으로도 찾아보세요.</p>}
      <div className="grid grid-cols-[repeat(auto-fill,minmax(min(200px,100%),1fr))] gap-4">
        {items?.map((it) => <ProductCard key={it.id} item={it} />)}
      </div>
    </main>
  );
}

export default function SearchPage() {
  return (
    <>
      <Header withSearch />
      <Suspense>
        <Results />
      </Suspense>
    </>
  );
}
