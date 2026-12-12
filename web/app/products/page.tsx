"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import Header from "@/components/Header";
import ProductBrowser from "@/components/ProductBrowser";
import type { SortId } from "@/lib/types";

function All() {
  const params = useSearchParams();
  const router = useRouter();
  const ingredient = params.get("ingredient") ?? "";
  const sort = (params.get("sort") as SortId | null) ?? "popular";
  return (
    <main className="mx-auto flex max-w-[1240px] flex-col gap-6 px-5 pb-40 pt-8 md:px-8">
      <div className="flex flex-col gap-1.5">
        <h1 className="text-[26px] font-extrabold tracking-[-0.035em]">전체 상품</h1>
        <p className="text-[15px] text-muted">성분으로 거르고, 인기·리뷰·평점·가격 순으로 정렬해 보세요.</p>
      </div>
      <ProductBrowser
        mode="full"
        initial={{ ingredient, sort }}
        onChange={(f) => {
          const q = new URLSearchParams({ ...(f.ingredient ? { ingredient: f.ingredient } : {}), ...(f.sort !== "popular" ? { sort: f.sort } : {}) });
          router.replace(q.size ? `/products?${q}` : "/products", { scroll: false });
        }}
      />
    </main>
  );
}

export default function ProductsPage() {
  return (
    <>
      <Header />
      <Suspense>
        <All />
      </Suspense>
    </>
  );
}
