"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import LoginPrompt from "@/components/LoginPrompt";
import { Thumb } from "@/components/ProductCard";
import { api } from "@/lib/api";
import { fmtDate, krw, orderNo, orderTitle, STATUS } from "@/lib/orders";
import { useStore } from "@/lib/store";
import type { Order, OrderStatus } from "@/lib/types";

const FILTERS: [OrderStatus | "all", string][] = [
  ["all", "전체"],
  ["paid", "결제완료"],
  ["shipping", "배송중"],
  ["delivered", "배송완료"],
  ["cancelled", "취소"],
  ["refunded", "환불"],
];

/** 주문 내역: 최근 주문부터. 배송이 끝난 상품은 여기서 바로 후기를 쓸 수 있다. */
export default function OrdersPage() {
  const { ready, loggedIn } = useStore();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [filter, setFilter] = useState<OrderStatus | "all">("all");

  useEffect(() => {
    if (loggedIn) api.orders().then(setOrders).catch(() => setOrders([]));
  }, [loggedIn]);

  const shown = (orders ?? []).filter((o) => filter === "all" || o.status === filter);

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-[880px] flex-col gap-6 px-5 pb-40 pt-10">
        <div className="flex items-center gap-3">
          <Link href="/my" className="text-sm text-muted">마이페이지</Link>
          <span className="text-muted">/</span>
          <h1 className="text-[28px] font-extrabold">주문 내역</h1>
        </div>
        {ready && !loggedIn && <LoginPrompt what="주문 내역" />}
        {loggedIn && (
          <div className="flex flex-wrap gap-2" role="group" aria-label="상태로 보기">
            {FILTERS.map(([k, label]) => (
              <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)} className="chip rounded-full">
                {label}
                {orders && k !== "all" && ` ${orders.filter((o) => o.status === k).length}`}
              </button>
            ))}
          </div>
        )}
        {loggedIn && orders === null && <p className="text-muted">불러오는 중…</p>}
        {loggedIn && orders && shown.length === 0 && (
          <div className="flex flex-col items-center gap-3 rounded-xl bg-soft p-10 text-center">
            <p className="text-ink-2">{orders.length === 0 ? "아직 주문한 영양제가 없어요." : "이 상태의 주문이 없어요."}</p>
            <Link href="/" className="btn btn-primary">영양제 둘러보기</Link>
          </div>
        )}
        <ul className="flex flex-col gap-4">
          {shown.map((o) => {
            const toReview = o.status === "delivered" ? o.lines.filter((l) => !l.reviewed && l.item).length : 0;
            return (
              <li key={o.id} className="card flex flex-col gap-4 rounded-[18px] p-5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded-full px-2.5 py-1 text-[13px] font-bold ${STATUS[o.status].cls}`}>{STATUS[o.status].label}</span>
                  <span className="text-sm text-muted">
                    {fmtDate(o.created_at)} · 주문번호 {orderNo(o)}
                  </span>
                  <div className="flex-1" />
                  <Link href={`/orders/${o.id}`} className="flex min-h-11 items-center text-sm font-bold text-brand-ink">
                    주문 상세 ›
                  </Link>
                </div>
                <Link href={`/orders/${o.id}`} className="flex items-center gap-4">
                  <Thumb size={64} src={o.lines.find((l) => l.item?.image)?.item?.image} />
                  <div className="flex min-w-0 flex-col">
                    <span className="truncate text-[15px] font-medium">{orderTitle(o)}</span>
                    <span className="text-sm text-muted">
                      총 {o.lines.reduce((s, l) => s + l.qty, 0)}개
                      {o.payment ? ` · ${krw(o.payment.amount)} ${o.payment.status === "refunded" ? "환불됨" : o.payment.status === "approved" ? "결제" : ""}` : ""}
                    </span>
                  </div>
                </Link>
                {toReview > 0 && (
                  <Link href={`/orders/${o.id}#review`} className="btn btn-line self-start">
                    후기 쓰기 ({toReview})
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      </main>
    </>
  );
}
