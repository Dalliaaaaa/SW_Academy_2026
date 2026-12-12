"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Header from "@/components/Header";
import { CheckIcon } from "@/components/Icons";
import LoginPrompt from "@/components/LoginPrompt";
import { Thumb } from "@/components/ProductCard";
import ReviewForm from "@/components/ReviewForm";
import { api } from "@/lib/api";
import { fmtDate, krw, orderNo, STATUS, STEPS } from "@/lib/orders";
import { useStore } from "@/lib/store";
import type { Order, Payment } from "@/lib/types";

const PAY_STATUS: Record<Payment["status"], string> = {
  ready: "결제 대기",
  approved: "결제 완료",
  failed: "결제 실패",
  refunded: "환불 완료",
  refund_failed: "환불 실패",
};

/** 결제 정보: 금액·카드·승인번호, 자동 환불까지 남은 시간, 지금 환불하기 */
function PaymentBox({ p, total, busy, onRefund }: { p: Payment; total: number | null; busy: boolean; onRefund: () => void }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const due = p.refund_due_at ? new Date(p.refund_due_at.endsWith("Z") || p.refund_due_at.includes("+") ? p.refund_due_at : p.refund_due_at + "Z").getTime() : null;
  const left = due ? Math.max(0, Math.round((due - now) / 1000)) : null;
  return (
    <section className="card flex flex-col gap-2.5 rounded-2xl p-5" aria-labelledby="pay-h">
      <div className="flex items-center gap-2">
        <h2 id="pay-h" className="text-lg font-extrabold">결제</h2>
        <span className="rounded-full bg-soft px-2.5 py-0.5 text-xs font-bold text-ink-2">KG이니시스 테스트</span>
        <span className={`ml-auto text-sm font-bold ${p.status === "approved" ? "text-brand-ink" : p.status.endsWith("failed") ? "text-warn" : "text-muted"}`}>
          {PAY_STATUS[p.status]}
        </span>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
        <dt className="text-muted">결제 금액</dt>
        <dd className="font-bold">{krw(p.amount)}{total != null && total !== p.amount ? ` (상품 금액 ${krw(total)})` : ""}</dd>
        {p.card_num && (<><dt className="text-muted">카드</dt><dd>{p.card_num}</dd></>)}
        {p.appl_num && (<><dt className="text-muted">승인번호</dt><dd>{p.appl_num}</dd></>)}
        {p.approved_at && (<><dt className="text-muted">결제 시각</dt><dd>{fmtDate(p.approved_at, true)}</dd></>)}
        {p.refunded_at && (<><dt className="text-muted">환불 시각</dt><dd>{fmtDate(p.refunded_at, true)}</dd></>)}
      </dl>
      {p.status === "approved" && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl bg-warn-bg p-3 text-sm text-warn">
          <span className="flex-1">
            {left == null ? "자동 환불이 꺼져 있어요." : left > 0 ? `${Math.floor(left / 60)}분 ${left % 60}초 뒤 자동으로 환불돼요.` : "곧 환불돼요 (서버가 처리 중)."}
          </span>
          <button type="button" disabled={busy} className="btn btn-line bg-white" onClick={() => confirm("지금 바로 환불할까요?") && onRefund()}>
            지금 환불하기
          </button>
        </div>
      )}
      {p.error && p.status !== "refunded" && <p className="text-sm text-warn">{p.error}</p>}
    </section>
  );
}

function OrderDetail() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const placed = params.get("placed") === "1";
  const paid = params.get("paid") === "1";
  const router = useRouter();
  const store = useStore();
  const [o, setO] = useState<Order | null>(null);
  const [missing, setMissing] = useState(false);
  const [writing, setWriting] = useState<string | null>(null);
  const [demo, setDemo] = useState(false);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!store.loggedIn) return;
    api.orderDetail(id).then(setO).catch(() => setMissing(true));
    api.meta().then((m) => setDemo(Boolean(m.demo))).catch(() => {});
    if (paid) store.reload();                    // 결제로 장바구니·영양제함이 바뀌었다
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, store.loggedIn]);

  // 자동 환불을 기다리는 동안 10초마다 다시 읽는다
  const waiting = o?.payment?.status === "approved" && Boolean(o.payment.refund_due_at);
  useEffect(() => {
    if (!waiting) return;
    const t = setInterval(() => api.orderDetail(id).then(setO).catch(() => {}), 10_000);
    return () => clearInterval(t);
  }, [waiting, id]);

  const act = async (fn: () => Promise<Order | void>, done: string) => {
    setBusy(true);
    setMsg("");
    try {
      const r = await fn();
      if (r) setO(r);
      setMsg(done);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "처리하지 못했어요");
    } finally {
      setBusy(false);
    }
  };

  if (store.ready && !store.loggedIn) {
    return (
      <main className="mx-auto max-w-[560px] px-5 py-16">
        <LoginPrompt what="주문 내역" />
      </main>
    );
  }
  if (missing) {
    return (
      <main className="mx-auto flex max-w-[560px] flex-col items-center gap-4 px-5 py-20 text-center">
        <h1 className="text-xl font-extrabold">주문을 찾을 수 없어요</h1>
        <Link href="/orders" className="btn btn-primary">주문 내역으로</Link>
      </main>
    );
  }
  if (!o) return <p className="px-5 py-20 text-center text-muted">불러오는 중…</p>;

  const stepAt = o.status === "cancelled" ? -1 : STEPS.indexOf(o.status);
  const confirmable = o.lines.filter((l) => l.can_confirm).length;
  const stepTime = [o.created_at, o.shipped_at, o.delivered_at];

  return (
    <main className="mx-auto flex max-w-[880px] flex-col gap-7 px-5 pb-40 pt-10">
      {paid && o.payment?.status && (
        <div role="status" className="flex items-start gap-3 rounded-2xl bg-mint p-5">
          <CheckIcon className="mt-0.5 flex-none text-brand-ink" />
          <div className="flex flex-col gap-1">
            <b className="text-lg text-brand-ink">결제를 마쳤어요</b>
            <span className="text-sm text-ink-2">테스트 결제라 잠시 뒤 자동으로 환불돼요. 아래에서 상태를 볼 수 있어요.</span>
          </div>
        </div>
      )}
      {placed && (
        <div role="status" className="flex items-start gap-3 rounded-2xl bg-mint p-5">
          <CheckIcon className="mt-0.5 flex-none text-brand-ink" />
          <div className="flex flex-col gap-1">
            <b className="text-lg text-brand-ink">주문을 마쳤어요</b>
            <span className="text-sm text-ink-2">상품을 받으면 아래 상품 칸의 ‘받았어요’를 누르고 상품마다 후기를 남길 수 있어요.</span>
          </div>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Link href="/orders" className="text-sm text-muted">주문 내역</Link>
        <span className="text-muted">/</span>
        <h1 className="text-[26px] font-extrabold">주문 상세</h1>
        <span className={`rounded-full px-2.5 py-1 text-[13px] font-bold ${STATUS[o.status].cls}`}>{STATUS[o.status].label}</span>
      </div>
      <p className="-mt-4 text-sm text-muted">
        {fmtDate(o.created_at, true)} 주문 · 주문번호 {orderNo(o)}
      </p>

      {o.payment && <PaymentBox p={o.payment} total={o.total} busy={busy} onRefund={() => act(async () => { await api.refundNow(o.payment!.id); return api.orderDetail(o.id); }, "환불했어요.")} />}

      {o.status === "cancelled" || o.status === "refunded" ? (
        <p className="rounded-xl bg-soft p-4 text-sm text-ink-2">
          {fmtDate(o.cancelled_at, true)}에 {o.status === "refunded" ? "결제를 환불한" : "취소한"} 주문이에요.
        </p>
      ) : (
        <ol className="grid grid-cols-3 gap-2" aria-label="배송 단계">
          {STEPS.map((s, i) => (
            <li key={s} className="flex flex-col gap-1.5" aria-current={i === stepAt ? "step" : undefined}>
              <span className={`h-1.5 rounded-full ${i <= stepAt ? "bg-brand" : "bg-line-2"}`} />
              <b className={`text-sm ${i <= stepAt ? "text-brand-ink" : "text-muted"}`}>{STATUS[s].label}</b>
              <span className="text-xs text-muted">{i <= stepAt ? fmtDate(stepTime[i]) : ""}</span>
            </li>
          ))}
        </ol>
      )}

      <div className="flex flex-wrap gap-2">
        {o.can_cancel && (
          <button
            type="button"
            disabled={busy}
            className="btn btn-line"
            onClick={() => confirm("이 주문을 취소할까요?") && act(() => api.cancelOrder(o.id), "주문을 취소했어요.")}
          >
            주문 취소
          </button>
        )}
        <button
          type="button"
          disabled={busy}
          className="btn btn-line"
          onClick={() =>
            act(async () => {
              await api.reorder(o.id);
              await store.reload();
              router.push("/cart");
            }, "장바구니에 담았어요.")
          }
        >
          다시 담기
        </button>
        {demo && o.status === "paid" && (
          <button type="button" disabled={busy} className="min-h-11 px-3 text-sm text-muted underline" onClick={() => act(() => api.shipOrder(o.id), "배송을 시작한 것으로 바꿨어요.")}>
            (개발용) 배송 시작
          </button>
        )}
      </div>
      {msg && (
        <p role="status" className="-mt-3 text-sm text-brand-ink">
          {msg}
        </p>
      )}

      <section id="review" className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-extrabold">주문 상품</h2>
          {confirmable >= 2 && (
            <button
              type="button"
              disabled={busy}
              className="text-sm font-bold text-brand-ink underline-offset-2 hover:underline"
              onClick={() => confirm(`${confirmable}개 상품을 모두 받은 것으로 할까요?`) && act(() => api.confirmOrder(o.id), "모두 받은 것으로 처리했어요. 상품마다 후기를 쓸 수 있어요.")}
            >
              모두 받았어요
            </button>
          )}
        </div>
        <ul className="border-t border-line">
          {o.lines.map((l) => (
            <li key={l.item_id} className="flex flex-col gap-3 border-b border-line py-4">
              <div className="flex flex-wrap items-center gap-4">
                <Thumb size={64} src={l.item?.image} />
                <div className="flex min-w-0 flex-[1_1_220px] flex-col">
                  <span className="text-xs text-muted">{l.item?.brand}</span>
                  {l.item ? (
                    <Link href={`/products/${l.item_id}`} className="text-[15px] font-medium">
                      {l.item.name}
                    </Link>
                  ) : (
                    <span className="text-[15px] text-muted">판매가 끝난 상품 ({l.item_id})</span>
                  )}
                  <span className="text-sm text-muted">{l.qty}개</span>
                </div>
                {/* 이 상품 칸 오른쪽: 받았어요(구매 확정) → 후기 쓰기 → 후기 보기 */}
                <div className="ml-auto flex flex-none flex-col items-end gap-1">
                  {l.can_confirm ? (
                    <button
                      type="button"
                      disabled={busy}
                      className="btn btn-primary !min-h-10 !px-4 !text-sm"
                      onClick={() =>
                        confirm(`‘${l.item?.name ?? "이 상품"}’을(를) 받으셨나요?\n구매를 확정하면 이 상품은 취소할 수 없어요.`) &&
                        act(() => api.confirmLine(o.id, l.item_id), "받은 것으로 처리했어요. 이제 후기를 쓸 수 있어요.")
                      }
                    >
                      받았어요
                    </button>
                  ) : l.item && (l.confirmed_at || o.status === "delivered") ? (
                    l.reviewed ? (
                      <Link href="/my/reviews" className="btn btn-line !min-h-10 !px-4 !text-sm">
                        <CheckIcon size={15} /> 후기 보기
                      </Link>
                    ) : writing !== l.item_id ? (
                      <button type="button" className="btn btn-outline !min-h-10 !px-4 !text-sm" onClick={() => setWriting(l.item_id)}>
                        후기 쓰기
                      </button>
                    ) : null
                  ) : null}
                  {(l.confirmed_at || o.status === "delivered") && <span className="text-[12px] text-muted">구매 확정{l.confirmed_at ? ` · ${fmtDate(l.confirmed_at)}` : ""}</span>}
                </div>
              </div>
              {writing === l.item_id && (
                <ReviewForm
                  itemId={l.item_id}
                  onCancel={() => setWriting(null)}
                  onSaved={() => {
                    setWriting(null);
                    setO((x) => (x ? { ...x, lines: x.lines.map((y) => (y.item_id === l.item_id ? { ...y, reviewed: true } : y)) } : x));
                    setMsg("후기를 올렸어요. 고마워요!");
                  }}
                />
              )}
            </li>
          ))}
        </ul>
        {o.status !== "delivered" && o.status !== "cancelled" && o.status !== "refunded" && (
          <p className="text-sm text-muted">상품을 받으면 그 상품 칸의 ‘받았어요’를 눌러 주세요. 그 뒤에 상품마다 후기를 쓸 수 있어요.</p>
        )}
      </section>

      {o.address && (
        <section className="flex flex-col gap-2">
          <h2 className="text-lg font-extrabold">배송지</h2>
          <div className="rounded-xl bg-panel p-4 text-[15px] leading-relaxed">
            <b>{o.address.recipient}</b> · {o.address.phone}
            <br />
            {o.address.zipcode && `(${o.address.zipcode}) `}
            {o.address.address1} {o.address.address2}
            {o.memo && (
              <>
                <br />
                <span className="text-sm text-muted">요청 사항: {o.memo}</span>
              </>
            )}
          </div>
        </section>
      )}
    </main>
  );
}

export default function OrderPage() {
  return (
    <>
      <Header />
      <Suspense fallback={<p className="px-5 py-20 text-center text-muted">불러오는 중…</p>}>
        <OrderDetail />
      </Suspense>
    </>
  );
}
