"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CloseIcon, SearchIcon } from "@/components/Icons";
import { Thumb } from "@/components/ProductCard";
import { api } from "@/lib/api";
import { useStore } from "@/lib/store";
import type { Item, Option } from "@/lib/types";
import { BackButton } from "@/components/Header";
import Steps from "@/components/Steps";

/** 가입 2단계: 복용하고 있는 영양제 (+ 선택: 건강 목표). */
export default function SignupStep2() {
  const router = useRouter();
  const store = useStore();
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Item[]>([]);
  const [goals, setGoals] = useState<Option[]>([]);
  const [picked, setPicked] = useState<string[]>([]);

  useEffect(() => {
    api.meta().then((m) => setGoals(m.goals)).catch(() => {});
  }, []);
  useEffect(() => {
    if (store.ready && store.me) setPicked(store.me.goals);
  }, [store.ready, store.me]);
  useEffect(() => {
    if (!q.trim()) return setResults([]);
    const t = setTimeout(() => api.search(q, 5).then(setResults).catch(() => {}), 200);
    return () => clearTimeout(t);
  }, [q]);

  const toggleGoal = (id: string) =>
    setPicked((g) => (g.includes(id) ? g.filter((x) => x !== id) : g.length >= 3 ? g : [...g, id]));

  // 막 가입하고 온 화면(?new=1)인지, 회원정보 수정 중인지
  const [isNew, setIsNew] = useState(false);
  useEffect(() => setIsNew(new URLSearchParams(window.location.search).get("new") === "1"), []);

  const finish = async () => {
    if (store.loggedIn) await store.saveGoals(picked);
    router.push(isNew ? "/" : "/my");
  };

  return (
    <main className="mx-auto flex max-w-[560px] flex-col gap-7 px-5 pb-14 pt-6">
      <BackButton fallback={isNew ? "/" : "/signup"} className="-mb-3 -ml-1" />
      <Steps step={2} />
      <div className="flex flex-col gap-2">
        <span className="text-sm font-bold text-brand-ink">2 / 2 · 복용 영양제</span>
        <h1 className="text-[26px] font-extrabold leading-snug">
          지금 드시는 영양제를
          <br />알려 주세요
        </h1>
        <p className="text-[15px] text-muted">이미 드시는 성분은 빼고, 함께 먹으면 좋은 것을 추천해 드려요.</p>
      </div>

      <div>
        <label className={`flex h-[52px] items-center gap-2 border-2 border-brand px-3.5 ${results.length ? "rounded-t-[14px]" : "rounded-[14px]"}`}>
          <SearchIcon size={18} className="text-brand-ink" />
          <span className="sr-only">영양제 찾기</span>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="제품명 또는 성분 (예: lutein, 칼슘)"
            className="min-w-0 flex-1 text-base outline-none"
          />
        </label>
        {results.length > 0 && (
          <ul className="rounded-b-[14px] border-2 border-t-0 border-brand p-1.5">
            {results.map((it) => (
              <li key={it.id} className="flex items-center gap-3 rounded-[10px] px-2 py-1.5">
                <Thumb size={40} src={it.image} />
                <div className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate text-sm">{it.name}</span>
                  <span className="text-xs text-muted">
                    {it.brand} · 주성분 {it.main?.name}
                  </span>
                </div>
                <button
                  type="button"
                  aria-label={`${it.name} 추가`}
                  onClick={() => {
                    store.addToCabinet(it);
                    setQ("");
                  }}
                  className="grid h-11 w-11 place-items-center rounded-[10px] border border-mint-line text-xl text-brand-ink"
                >
                  +
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <section className="flex flex-col gap-2.5">
        <h2 className="text-base font-bold">
          추가한 영양제 <span className="text-brand">{store.cabinet.length}</span>
        </h2>
        {store.cabinet.map((c) => (
          <div key={c.item.id} className="card flex items-center gap-3 rounded-[14px] py-2.5 pl-3 pr-1.5">
            <Thumb size={44} src={c.item.image} />
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-[15px]">{c.item.name}</span>
              <span className="text-xs text-muted">주성분 {c.item.main?.name}</span>
            </div>
            <button type="button" aria-label="빼기" onClick={() => store.removeFromCabinet(c.item.id)} className="grid h-11 w-11 place-items-center text-muted">
              <CloseIcon />
            </button>
          </div>
        ))}
      </section>

      <fieldset>
        <legend className="mb-2.5 text-base font-bold">
          관심 있는 건강 목표 <span className="text-sm font-normal text-muted">(선택 · 3개까지)</span>
        </legend>
        <div className="flex flex-wrap gap-2">
          {goals.map((g) => (
            <button key={g.id} type="button" aria-pressed={picked.includes(g.id)} onClick={() => toggleGoal(g.id)} className="chip rounded-xl">
              {g.name}
            </button>
          ))}
        </div>
      </fieldset>

      <div className="flex gap-2.5">
        <button type="button" className="btn btn-line h-14 flex-1 rounded-[14px]" onClick={() => router.push(isNew ? "/" : "/my")}>
          {isNew ? "나중에 할게요" : "취소"}
        </button>
        <button type="button" className="btn btn-primary h-14 flex-[2] rounded-[14px] text-base" onClick={finish}>
          {isNew ? "가입 완료" : "수정 완료"}
        </button>
      </div>
    </main>
  );
}
