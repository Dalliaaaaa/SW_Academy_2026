"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import { SearchIcon } from "@/components/Icons";
import { Thumb } from "@/components/ProductCard";
import { api } from "@/lib/api";
import { daysLeft, useStore } from "@/lib/store";
import LoginPrompt from "@/components/LoginPrompt";
import type { Item, Option } from "@/lib/types";

const PREGNANCY = { none: "해당 없음", planning: "임신 준비 중", pregnant: "임신 중", lactating: "수유 중" } as const;

export default function CabinetPage() {
  const store = useStore();
  const { cabinet, profile } = store;
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Item[]>([]);
  const [meta, setMeta] = useState<{ goals: Option[]; allergens: Option[] }>({ goals: [], allergens: [] });

  useEffect(() => {
    api.meta().then(setMeta).catch(() => {});
  }, []);

  useEffect(() => {
    if (!q.trim()) return setResults([]);
    const t = setTimeout(() => api.search(q, 6).then(setResults).catch(() => {}), 200);
    return () => clearTimeout(t);
  }, [q]);

  const names = (ids: string[], opts: Option[]) => ids.map((i) => opts.find((o) => o.id === i)?.name ?? i).join(" · ");
  const ingredients = [...new Set(cabinet.flatMap((c) => c.item.ingredients))];
  const mains = [...new Set(cabinet.map((c) => c.item.main?.name).filter(Boolean))];

  return (
    <>
      <Header />
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-start gap-8 px-5 pb-40 pt-10 md:px-8">
        <main className="flex min-w-0 flex-[999_1_560px] flex-col gap-5">
          <div className="flex flex-col gap-1.5">
            <h1 className="text-[28px] font-extrabold">
              내 영양제함 <span className="text-brand">{cabinet.length}</span>
            </h1>
            <p className="text-[15px] text-muted">여기 있는 영양제를 기준으로 겹치지 않는 영양제를 추천해요</p>
          </div>

          <div className="relative">
            <label className="flex h-[50px] items-center gap-2 rounded-[14px] border border-line-2 px-3.5 focus-within:border-brand">
              <SearchIcon size={18} className="text-muted" />
              <span className="sr-only">영양제 찾기</span>
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="먹고 있는 영양제 이름 또는 성분 (예: lutein, 마그네슘)"
                className="min-w-0 flex-1 text-[15px] outline-none"
              />
            </label>
            {results.length > 0 && (
              <ul className="absolute inset-x-0 top-[54px] z-10 rounded-[14px] border border-line-2 bg-white p-1.5 shadow-lg">
                {results.map((it) => (
                  <li key={it.id} className="flex items-center gap-3 rounded-[10px] px-2 py-1.5">
                    <Thumb size={40} src={it.image} />
                    <div className="flex min-w-0 flex-1 flex-col">
                      <span className="truncate text-sm">{it.name}</span>
                      <span className="text-xs text-muted">주성분 {it.main?.name}</span>
                    </div>
                    <button
                      type="button"
                      className="btn btn-outline h-10 min-h-10 px-3 text-sm"
                      onClick={() => {
                        store.addToCabinet(it);
                        setQ("");
                      }}
                    >
                      + 추가
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {store.ready && !store.loggedIn && <LoginPrompt what="영양제함" />}
          {store.loggedIn && cabinet.length === 0 && (
            <p className="rounded-xl bg-soft p-6 text-center text-ink-2">지금 드시는 영양제를 검색해서 넣어 주세요.</p>
          )}
          <ul className="flex flex-col gap-3">
            {cabinet.map((c) => {
              const left = daysLeft(c);
              return (
                <li key={c.item.id} className="card flex flex-wrap items-center gap-4 p-4">
                  <Thumb size={72} src={c.item.image} />
                  <div className="flex min-w-0 flex-[1_1_240px] flex-col gap-1.5">
                    <Link href={`/products/${c.item.id}`} className="font-medium">
                      {c.item.name}
                    </Link>
                    <div className="flex flex-wrap gap-1">
                      {c.item.ingredients.map((n) => (
                        <span key={n} className="rounded-md bg-soft px-2 py-1 text-xs text-ink-2">
                          {n}
                        </span>
                      ))}
                    </div>
                    <label className="flex items-center gap-2 text-[13px] text-muted">
                      한 통에
                      <input
                        type="number"
                        min={1}
                        value={c.days ?? ""}
                        onChange={(e) => store.setDays(c.item.id, e.target.value ? Number(e.target.value) : null)}
                        className="h-8 w-16 rounded-lg border border-line-2 px-2 text-ink"
                      />
                      일분
                      {left != null && <b className={left <= 7 ? "text-warn" : "text-ink-2"}>· 약 {left}일분 남음</b>}
                    </label>
                  </div>
                  <label className="flex min-h-11 cursor-pointer items-center gap-2.5 text-sm text-ink-2">
                    재구매 알림
                    <input type="checkbox" className="peer sr-only" checked={c.reorder} onChange={() => store.toggleReorder(c.item.id)} />
                    <span className="relative h-[26px] w-[46px] rounded-full bg-[#c9cfcc] transition-colors peer-checked:bg-brand peer-focus-visible:ring-2 peer-focus-visible:ring-brand after:absolute after:left-[3px] after:top-[3px] after:h-5 after:w-5 after:rounded-full after:bg-white after:shadow after:transition-all peer-checked:after:left-[23px]" />
                  </label>
                  <button type="button" className="btn btn-line" onClick={() => store.removeFromCabinet(c.item.id)}>
                    삭제
                  </button>
                </li>
              );
            })}
          </ul>
        </main>

        <aside className="flex w-full max-w-[380px] flex-[1_1_300px] flex-col gap-4">
          <section className="card flex flex-col gap-3 rounded-[18px] p-5">
            <h2 className="text-[17px] font-extrabold">지금 드시는 성분</h2>
            <div className="flex flex-wrap gap-1.5">
              {ingredients.length === 0 && <span className="text-sm text-muted">아직 없어요</span>}
              {ingredients.map((n) => (
                <span key={n} className="rounded-full bg-mint-2 px-3 py-1.5 text-[13px] text-brand-ink">
                  {n}
                </span>
              ))}
            </div>
            {mains.length > 0 && (
              <p className="text-[13px] leading-relaxed text-muted">
                주성분이 {mains.join("·")}인 상품은 추천에서 빠지고, 같이 먹으면 좋은 성분은 앞에 나와요.
              </p>
            )}
          </section>
          <section className="card flex flex-col gap-2.5 rounded-[18px] p-5 text-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-[17px] font-extrabold">유의사항</h2>
              <Link href="/signup" className="flex min-h-11 items-center text-brand-ink">
                수정
              </Link>
            </div>
            {!profile.health_consent && <p className="text-[13px] text-warn">건강 정보 동의 전이라 아래 내용은 추천에 쓰지 않아요.</p>}
            <div className="flex justify-between gap-4">
              <span className="text-muted">알레르기</span>
              <span className="text-right">{names(profile.allergens, meta.allergens) || "없음"}</span>
            </div>
            <div className="flex justify-between gap-4">
              <span className="text-muted">임신·수유</span>
              <span>{PREGNANCY[profile.pregnancy]}</span>
            </div>
            <div className="flex justify-between gap-4">
              <span className="text-muted">건강 목표</span>
              <span className="text-right">{names(profile.goals, meta.goals) || "없음"}</span>
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
