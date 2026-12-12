"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import LoginPrompt from "@/components/LoginPrompt";
import { Thumb } from "@/components/ProductCard";
import ReviewForm from "@/components/ReviewForm";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/orders";
import { useStore } from "@/lib/store";
import type { MyReview } from "@/lib/types";

/** 내가 쓴 후기: 고치기·지우기. */
export default function MyReviewsPage() {
  const { ready, loggedIn } = useStore();
  const [rows, setRows] = useState<MyReview[] | null>(null);
  const [editing, setEditing] = useState<string | null>(null);

  useEffect(() => {
    if (loggedIn) api.myReviews().then(setRows).catch(() => setRows([]));
  }, [loggedIn]);

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-[880px] flex-col gap-6 px-5 pb-40 pt-10">
        <div className="flex items-center gap-3">
          <Link href="/my" className="text-sm text-muted">마이페이지</Link>
          <span className="text-muted">/</span>
          <h1 className="text-[28px] font-extrabold">내 후기</h1>
        </div>
        {ready && !loggedIn && <LoginPrompt what="후기" />}
        {rows && rows.length === 0 && (
          <p className="rounded-xl bg-soft p-6 text-center text-ink-2">
            아직 쓴 후기가 없어요. 배송이 끝난 주문에서 후기를 남길 수 있어요.{" "}
            <Link href="/orders" className="font-bold text-brand-ink underline">주문 내역</Link>
          </p>
        )}
        <ul className="flex flex-col gap-4">
          {rows?.map((r) => (
            <li key={r.id} className="card flex flex-col gap-2 rounded-2xl p-5">
              <Link href={`/products/${r.item_id}`} className="flex items-center gap-3.5 text-[15px] font-medium">
                <Thumb size={64} src={r.item?.image} />
                <span className="min-w-0">{r.item?.name ?? r.item_id}</span>
              </Link>
              {editing === r.id ? (
                <ReviewForm
                  itemId={r.item_id}
                  existing={r}
                  onCancel={() => setEditing(null)}
                  onSaved={(n) => {
                    setEditing(null);
                    setRows((x) => x?.map((y) => (y.id === r.id ? { ...y, rating: n.rating, text: n.text } : y)) ?? null);
                  }}
                />
              ) : (
                <>
                  <span className="text-[#f5a524]" aria-label={`${r.rating}점`}>
                    {"★".repeat(r.rating)}
                    <span className="text-[#d3d6d4]">{"★".repeat(5 - r.rating)}</span>
                  </span>
                  <p className="whitespace-pre-line text-[15px] leading-relaxed">{r.text}</p>
                  <div className="flex items-center gap-2 text-sm text-muted">
                    {fmtDate(r.created_at)}
                    <div className="flex-1" />
                    <button type="button" className="min-h-11 px-2" onClick={() => setEditing(r.id)}>
                      고치기
                    </button>
                    <button
                      type="button"
                      className="min-h-11 px-2"
                      onClick={async () => {
                        if (!confirm("이 후기를 지울까요?")) return;
                        await api.deleteReview(r.item_id, r.id);
                        setRows((x) => x?.filter((y) => y.id !== r.id) ?? null);
                      }}
                    >
                      지우기
                    </button>
                  </div>
                </>
              )}
            </li>
          ))}
        </ul>
      </main>
    </>
  );
}
