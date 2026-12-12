"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import Header from "@/components/Header";
import { Thumb } from "@/components/ProductCard";
import ReviewForm from "@/components/ReviewForm";
import { api, API_URL, PROVIDER_KO, socialStartUrl } from "@/lib/api";
import { forgetChat } from "@/lib/chat";
import { fmtDate, orderTitle, STATUS } from "@/lib/orders";
import { useStore } from "@/lib/store";
import type { Address, Order, Reviewable, SocialProvider } from "@/lib/types";

const PREG: Record<string, string> = { none: "해당 없음", planning: "임신 준비 중", pregnant: "임신 중", lactating: "수유 중" };
const LOGINS: ("email" | SocialProvider)[] = ["kakao", "naver", "google", "email"];

/** 마이페이지: 주문·후기·재구매 알림·배송지·로그인 수단·로그아웃을 한곳에서. */
export default function MyPage() {
  const store = useStore();
  const router = useRouter();
  const { me, ready, loggedIn, cabinet, wishlist } = store;
  const [orders, setOrders] = useState<Order[]>([]);
  const [todo, setTodo] = useState<Reviewable[]>([]);
  const [writing, setWriting] = useState<string | null>(null);
  const [addr, setAddr] = useState<Address | null>(null);
  const [providers, setProviders] = useState<Record<string, { configured: boolean }>>({});
  const [allergenName, setAllergenName] = useState<Record<string, string>>({});

  const [demo, setDemo] = useState(false);
  useEffect(() => {
    api.meta().then((m) => setDemo(Boolean(m.demo))).catch(() => {});
  }, []);

  const leaving = useRef(false);     // 로그아웃·탈퇴로 나가는 중이면 로그인 화면으로 보내지 않는다

  useEffect(() => {
    if (ready && !loggedIn && !leaving.current) router.replace("/login?next=/my");
  }, [ready, loggedIn, router]);

  useEffect(() => {
    if (!loggedIn) return;
    api.orders().then(setOrders).catch(() => {});
    api.reviewable().then(setTodo).catch(() => {});
    api.address().then(setAddr).catch(() => {});
    fetch(`${API_URL}/auth/providers`).then((r) => r.json()).then(setProviders).catch(() => {});
    api.meta().then((m) => setAllergenName(Object.fromEntries(m.allergens.map((a) => [a.id, a.name])))).catch(() => {});
  }, [loggedIn]);

  if (!me) return <><Header /><p className="px-5 py-20 text-center text-muted">불러오는 중…</p></>;

  const active = orders.filter((o) => o.status === "paid" || o.status === "shipping");
  const reminders = cabinet.filter((c) => c.reorder);
  const h = me.health;

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-[880px] flex-col gap-8 px-5 pb-40 pt-10">
        <section className="flex flex-wrap items-center gap-4">
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <h1 className="text-[26px] font-extrabold">{me.nickname ?? me.name ?? "회원"}님</h1>
            <span className="text-sm text-muted">
              {me.name}
              {me.nickname ? "" : " · 닉네임을 정해 주세요"} · {me.email ?? "이메일 없음"}
            </span>
          </div>
          <Link href="/signup" className="btn btn-line">회원 정보 수정</Link>
        </section>

        <nav className="grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="바로 가기">
          {[
            ["/orders", "진행 중 주문", active.length],
            ["/orders", "후기 쓸 상품", todo.length],
            ["/wishlist", "관심", wishlist.length],
            ["/cabinet", "영양제함", cabinet.length],
          ].map(([href, label, n]) => (
            <Link key={label as string} href={href as string} className="card flex flex-col gap-1 rounded-2xl p-4">
              <span className="text-[13px] text-muted">{label}</span>
              <b className="text-2xl text-ink-strong">{n}</b>
            </Link>
          ))}
        </nav>

        <section className="flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-extrabold">주문·배송</h2>
            <Link href="/orders" className="flex min-h-11 items-center text-sm font-bold text-brand-ink">전체 보기 ›</Link>
          </div>
          {orders.length === 0 ? (
            <p className="rounded-xl bg-soft p-5 text-sm text-ink-2">아직 주문이 없어요.</p>
          ) : (
            <ul className="flex flex-col divide-y divide-line rounded-2xl border border-line">
              {orders.slice(0, 3).map((o) => (
                <li key={o.id}>
                  <Link href={`/orders/${o.id}`} className="flex items-center gap-3 px-4 py-3.5">
                    <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${STATUS[o.status].cls}`}>{STATUS[o.status].label}</span>
                    <span className="min-w-0 flex-1 truncate text-[15px]">{orderTitle(o)}</span>
                    <span className="text-xs text-muted">{fmtDate(o.created_at)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        {todo.length > 0 && (
          <section className="flex flex-col gap-3">
            <h2 className="text-xl font-extrabold">후기를 기다리는 상품 {todo.length}</h2>
            <ul className="flex flex-col gap-3">
              {todo.map((t) => (
                <li key={t.item.id} className="card flex flex-col gap-3 rounded-2xl p-4">
                  <div className="flex items-center gap-3">
                    <Thumb size={52} src={t.item.image} />
                    <div className="flex min-w-0 flex-1 flex-col">
                      <span className="truncate text-[15px]">{t.item.name}</span>
                      <span className="text-xs text-muted">{fmtDate(t.delivered_at)} 받음</span>
                    </div>
                    {writing !== t.item.id && (
                      <button type="button" className="btn btn-outline" onClick={() => setWriting(t.item.id)}>
                        후기 쓰기
                      </button>
                    )}
                  </div>
                  {writing === t.item.id && (
                    <ReviewForm
                      itemId={t.item.id}
                      onCancel={() => setWriting(null)}
                      onSaved={() => {
                        setWriting(null);
                        setTodo((x) => x.filter((y) => y.item.id !== t.item.id));
                      }}
                    />
                  )}
                </li>
              ))}
            </ul>
            <Link href="/my/reviews" className="self-start text-sm text-muted underline">내가 쓴 후기 보기</Link>
          </section>
        )}

        <section className="flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-extrabold">재구매 알림</h2>
            <Link href="/cabinet" className="flex min-h-11 items-center text-sm font-bold text-brand-ink">영양제함에서 관리 ›</Link>
          </div>
          {reminders.length === 0 ? (
            <p className="rounded-xl bg-soft p-5 text-sm text-ink-2">알림을 켠 영양제가 없어요. 영양제함에서 상품마다 켤 수 있어요.</p>
          ) : (
            <ul className="flex flex-col divide-y divide-line rounded-2xl border border-line">
              {reminders.map((c) => (
                <li key={c.item.id} className="flex items-center gap-3 px-4 py-3.5">
                  <span className="min-w-0 flex-1 truncate text-[15px]">{c.item.name}</span>
                  <span className={`text-sm font-bold ${c.daysLeft != null && c.daysLeft <= 7 ? "text-warn" : "text-muted"}`}>
                    {c.daysLeft == null ? "날짜 미정" : c.daysLeft <= 0 ? "다 드셨어요" : `${c.daysLeft}일 남음`}
                  </span>
                  <button type="button" className="btn btn-line h-9 px-3 text-sm" onClick={() => store.addToCart(c.item)}>
                    담기
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-extrabold">유의사항</h2>
            <Link href="/signup" className="flex min-h-11 items-center text-sm font-bold text-brand-ink">고치기 ›</Link>
          </div>
          <div className="rounded-xl bg-panel p-4 text-sm leading-relaxed text-ink-2">
            {h ? (
              <>
                알레르기 {h.allergens.length ? h.allergens.map((a) => allergenName[a] ?? a).join(", ") : "없음"} · 임신·수유 {PREG[h.pregnancy]}
                {h.vegan && " · 비건"}
                {h.on_medication && " · 복용 중인 약 있음"}
              </>
            ) : (
              "건강 정보 수집에 동의하지 않아, 알레르기·임신 주의 표시는 보여 드리지 않아요."
            )}
          </div>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="text-xl font-extrabold">기본 배송지</h2>
          <div className="rounded-xl bg-panel p-4 text-sm leading-relaxed text-ink-2">
            {addr ? (
              <>
                <b className="text-ink">{addr.recipient}</b> · {addr.phone}
                <br />
                {addr.address1} {addr.address2}
              </>
            ) : (
              "첫 주문 때 입력한 주소가 여기에 저장돼요."
            )}
          </div>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="text-xl font-extrabold">로그인 수단</h2>
          <ul className="flex flex-col divide-y divide-line rounded-2xl border border-line">
            {LOGINS.map((p) => {
              const on = me.providers.includes(p);
              const canLink = p !== "email" && !on && providers[p]?.configured;
              return (
                <li key={p} className="flex min-h-14 items-center gap-3 px-4">
                  <span className="flex-1 text-[15px]">{p === "email" ? "이메일·비밀번호" : PROVIDER_KO[p]}</span>
                  {on ? (
                    <span className="text-sm font-bold text-brand-ink">연결됨</span>
                  ) : canLink ? (
                    <a href={socialStartUrl(p, "/my")} className="btn btn-line h-9 px-3 text-sm">
                      연결하기
                    </a>
                  ) : (
                    <span className="text-sm text-muted">연결 안 됨</span>
                  )}
                </li>
              );
            })}
          </ul>
        </section>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            className="btn btn-dark"
            onClick={async () => {
              leaving.current = true;
              await store.logout();
              router.push("/");
            }}
          >
            로그아웃
          </button>
          <button
            type="button"
            className="min-h-11 px-2 text-sm text-muted underline"
            onClick={async () => {
              if (!confirm("탈퇴하면 건강 정보, 영양제함, 주문, 후기가 모두 지워져요. 탈퇴할까요?")) return;
              const id = me.id;
              leaving.current = true;
              await store.withdraw();
              forgetChat(id);
              router.push("/");
            }}
          >
            회원 탈퇴
          </button>
        </div>
        {demo && (
          <Link href="/admin/data" className="self-center text-xs text-muted underline">
            (개발용) 데이터·DB 보기
          </Link>
        )}
      </main>
    </>
  );
}
