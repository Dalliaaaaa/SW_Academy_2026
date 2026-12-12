"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import LoginPrompt from "@/components/LoginPrompt";
import { price, Thumb } from "@/components/ProductCard";
import { api } from "@/lib/api";
import { goInicis, openInicis } from "@/lib/inicis";
import { krw, usd } from "@/lib/orders";
import { useStore } from "@/lib/store";
import type { Address, PaymentsConfig } from "@/lib/types";

const EMPTY: Address = { recipient: "", phone: "", zipcode: "", address1: "", address2: "" };

/**
 * 주문서: 상품 확인 → 배송지(기본 배송지 불러오기) → 결제.
 * 서버에 결제(KG이니시스 테스트)가 켜져 있으면 이니시스 결제창으로 카드 결제하고, 서버가 몇 분 뒤 자동 환불한다.
 * 꺼져 있으면 예전처럼 결제 없이 바로 '결제완료'로 주문한다.
 */
export default function CheckoutPage() {
  const store = useStore();
  const router = useRouter();
  const { cart, ready, loggedIn } = store;
  const [addr, setAddr] = useState<Address>(EMPTY);
  const [hadSaved, setHadSaved] = useState(false);
  const [memo, setMemo] = useState("");
  const [save, setSave] = useState(true);
  const [toCabinet, setToCabinet] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // 결제 설정: 불러오기 전에는 주문 버튼을 막는다 (설정을 못 받았다고 결제 없이 주문되면 안 된다)
  const [pay, setPay] = useState<PaymentsConfig | null>(null);
  const [payState, setPayState] = useState<"loading" | "ready" | "error">("loading");
  const loadPay = () => {
    setPayState("loading");
    api
      .meta()
      .then((m) => {
        setPay(m.payments ?? { enabled: false, provider: "", mid: "", test: true, auto_refund_minutes: null, test_amount: null });
        setPayState("ready");
      })
      .catch(() => setPayState("error"));
  };

  // 결제 화면에서 브라우저 '뒤로'로 돌아오면(페이지 캐시) 버튼을 다시 누를 수 있게
  useEffect(() => {
    const back = (e: PageTransitionEvent) => e.persisted && setBusy(false);
    window.addEventListener("pageshow", back);
    return () => window.removeEventListener("pageshow", back);
  }, []);

  useEffect(() => {
    loadPay();
    const fail = new URLSearchParams(window.location.search).get("payfail");   // 결제창에서 돌아온 실패 사유
    if (fail) setError(`결제가 완료되지 않았어요: ${fail}`);
  }, []);

  useEffect(() => {
    if (!loggedIn) return;
    api
      .address()
      .then((a) => {
        if (a) {
          setAddr({ ...a, zipcode: a.zipcode ?? "", address2: a.address2 ?? "" });
          setHadSaved(true);
        } else if (store.me?.name) {
          setAddr((x) => ({ ...x, recipient: x.recipient || (store.me?.name as string) }));
        }
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loggedIn]);

  const set = (p: Partial<Address>) => setAddr((a) => ({ ...a, ...p }));
  const totalKnown = cart.every((c) => c.item.price_usd != null && c.item.price != null);
  const totalUsd = cart.reduce((s, c) => s + (c.item.price_usd ?? 0) * c.qty, 0);
  const total = cart.reduce((s, c) => s + (c.item.price ?? 0) * c.qty, 0);
  const charge = pay?.test_amount ?? total;
  const count = cart.reduce((s, c) => s + c.qty, 0);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    const body = {
      address: { ...addr, zipcode: addr.zipcode || null, address2: addr.address2 || null },
      memo: memo || null,
      save_address: save,
      add_to_cabinet: toCabinet,
    };
    try {
      if (payState !== "ready" || !pay) throw new Error("결제 설정을 아직 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.");
      if (pay.enabled) {
        const p = await api.payPrepare(body);          // 주문(결제 대기) + 서명된 결제 요청 값
        if (p.mode === "redirect" && p.action) {
          goInicis(p.action, p.fields);                 // 이니시스 결제 화면으로 이동 → 끝나면 /pay/return 으로 돌아온다
          return;                                       // 페이지가 넘어갈 때까지 버튼은 '결제창 여는 중…'
        }
        await openInicis(p.js_url, p.fields);           // 결제를 마치면 이니시스가 서버로 → 주문 화면으로 돌아온다
        setBusy(false);
        return;
      }
      const o = await store.placeOrder(body);       // 결제 연동을 끈 개발 환경에서만 (서버도 결제 켜짐이면 거절)
      router.replace(`/orders/${o.id}?placed=1`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "주문하지 못했어요");
      setBusy(false);
    }
  };

  if (ready && !loggedIn) {
    return (
      <>
        <Header />
        <main className="mx-auto max-w-[560px] px-5 py-16">
          <LoginPrompt what="주문" />
        </main>
      </>
    );
  }

  if (ready && cart.length === 0) {
    return (
      <>
        <Header />
        <main className="mx-auto flex max-w-[560px] flex-col items-center gap-4 px-5 py-20 text-center">
          <h1 className="text-2xl font-extrabold">장바구니가 비어 있어요</h1>
          <div className="flex gap-2">
            <Link href="/" className="btn btn-primary">영양제 둘러보기</Link>
            <Link href="/orders" className="btn btn-line">주문 내역</Link>
          </div>
        </main>
      </>
    );
  }

  return (
    <>
      <Header />
      <form onSubmit={submit} className="mx-auto flex max-w-[1240px] flex-wrap items-start gap-8 px-5 pb-40 pt-10 md:px-8">
        <main className="flex min-w-0 flex-[999_1_560px] flex-col gap-8">
          <h1 className="text-[28px] font-extrabold">주문서</h1>

          <section className="flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-extrabold">배송지</h2>
              {hadSaved && <span className="rounded-full bg-mint px-3 py-1 text-[13px] font-bold text-brand-ink">기본 배송지를 불러왔어요</span>}
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5 text-sm font-bold">
                받는 분
                <input required maxLength={50} autoComplete="name" className="field font-normal" value={addr.recipient} onChange={(e) => set({ recipient: e.target.value })} />
              </label>
              <label className="flex flex-col gap-1.5 text-sm font-bold">
                연락처
                <input
                  required
                  inputMode="tel"
                  autoComplete="tel"
                  pattern="[0-9+\- ]{9,20}"
                  placeholder="010-0000-0000"
                  className="field font-normal"
                  value={addr.phone}
                  onChange={(e) => set({ phone: e.target.value })}
                />
              </label>
              <label className="flex flex-col gap-1.5 text-sm font-bold">
                우편번호 <span className="text-xs font-normal text-muted">선택</span>
                <input inputMode="numeric" autoComplete="postal-code" maxLength={10} className="field font-normal" value={addr.zipcode ?? ""} onChange={(e) => set({ zipcode: e.target.value })} />
              </label>
              <div className="hidden sm:block" />
              <label className="flex flex-col gap-1.5 text-sm font-bold sm:col-span-2">
                주소
                <input required minLength={2} maxLength={200} autoComplete="address-line1" placeholder="도로명 주소" className="field font-normal" value={addr.address1} onChange={(e) => set({ address1: e.target.value })} />
              </label>
              <label className="flex flex-col gap-1.5 text-sm font-bold sm:col-span-2">
                상세 주소
                <input maxLength={100} autoComplete="address-line2" placeholder="동·호수" className="field font-normal" value={addr.address2 ?? ""} onChange={(e) => set({ address2: e.target.value })} />
              </label>
              <label className="flex flex-col gap-1.5 text-sm font-bold sm:col-span-2">
                배송 요청 사항 <span className="text-xs font-normal text-muted">선택</span>
                <input maxLength={100} placeholder="예: 문 앞에 두고 가 주세요" className="field font-normal" value={memo} onChange={(e) => setMemo(e.target.value)} />
              </label>
            </div>
            <label className="flex min-h-11 items-center gap-2 text-sm text-ink-2">
              <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} className="h-[18px] w-[18px] accent-brand" />
              다음에도 이 주소로 받기 (기본 배송지로 저장)
            </label>
          </section>

          <section className="flex flex-col gap-3">
            <h2 className="text-xl font-extrabold">주문 상품 {count}개</h2>
            <ul className="border-t border-line">
              {cart.map((c) => (
                <li key={c.item.id} className="flex items-center gap-4 border-b border-line py-4">
                  <Thumb size={64} src={c.item.image} />
                  <div className="flex min-w-0 flex-1 flex-col">
                    <span className="text-xs text-muted">{c.item.brand}</span>
                    <span className="text-[15px]">{c.item.name}</span>
                  </div>
                  <span className="text-sm text-muted">{c.qty}개</span>
                  <b className="w-24 text-right text-sm">{price(c.item)}</b>
                </li>
              ))}
            </ul>
          </section>
        </main>

        <aside className="card flex w-full max-w-[380px] flex-[1_1_300px] flex-col gap-3.5 rounded-[20px] p-6 md:sticky md:top-6">
          <h2 className="text-lg font-extrabold">결제 정보</h2>
          <div className="flex justify-between text-[15px]">
            <span className="text-muted">상품 금액</span>
            <span>{totalKnown ? usd(totalUsd) : "가격 정보 없음"}</span>
          </div>
          <div className="flex justify-between text-[15px]">
            <span className="text-muted">배송비</span>
            <span>무료</span>
          </div>
          <div className="h-px bg-line" />
          {totalKnown && (
            <div className="flex items-baseline justify-between">
              <span className="font-bold">결제 금액</span>
              <span className="text-xl font-extrabold">{krw(charge)}</span>
            </div>
          )}
          <label className="flex min-h-11 items-center gap-2 text-[13px] text-ink-2">
            <input type="checkbox" checked={toCabinet} onChange={(e) => setToCabinet(e.target.checked)} className="h-[18px] w-[18px] accent-brand" />
            구매한 상품을 영양제함에 넣기 (추천에 반영)
          </label>
          {error && (
            <p role="alert" className="text-sm text-warn">
              {error}
            </p>
          )}
          <button type="submit" disabled={busy || payState !== "ready" || (pay?.enabled && !totalKnown)} className="btn btn-primary h-[54px] text-base">
            {payState === "loading"
              ? "결제 준비 중…"
              : payState === "error"
                ? "결제를 준비하지 못했어요"
                : pay?.enabled
                  ? busy
                    ? "결제창 여는 중…"
                    : `${totalKnown ? krw(charge) : ""} 결제하기`
                  : "테스트 주문 (결제 없음)"}
          </button>
          {payState === "error" ? (
            <p className="flex items-center justify-between gap-3 rounded-xl bg-warn-bg p-3 text-xs leading-relaxed text-warn">
              결제 서버에 연결하지 못했어요.
              <button type="button" onClick={loadPay} className="font-bold underline">
                다시 시도
              </button>
            </p>
          ) : payState === "loading" ? null : pay?.enabled ? (
            <p className="rounded-xl bg-warn-bg p-3 text-xs leading-relaxed text-warn">
              KG이니시스 <b>테스트 결제</b>예요 (상점 {pay.mid}). 실제 카드로 승인이 나고,
              {pay.auto_refund_minutes ? ` ${pay.auto_refund_minutes}분 뒤 자동으로 환불돼요.` : " 자동 환불은 꺼져 있어요."}
              {" "}환불은 주문 화면에서 바로 할 수도 있어요. 가격은 아마존 달러 가격을 환율로 바꾼 금액이에요.
            </p>
          ) : (
            <p className="text-xs leading-relaxed text-muted">결제 연동 전이라 실제 결제는 되지 않고, 주문은 바로 ‘결제완료’로 저장돼요.</p>
          )}
        </aside>
      </form>
    </>
  );
}
