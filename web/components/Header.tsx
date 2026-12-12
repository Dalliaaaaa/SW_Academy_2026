"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useStore } from "@/lib/store";
import { BoxIcon, CartIcon, ChevronDown, ChevronLeft, GridIcon, HeartIcon, HomeIcon, StarIcon, UserIcon, Wordmark } from "./Icons";
import RankTicker from "./RankTicker";
import SearchBox from "./SearchBox";

export const SERVICE_NAME = "oni";

const NAV = [
  { href: "/wishlist", label: "관심", Icon: HeartIcon },
  { href: "/cart", label: "장바구니", Icon: CartIcon },
  { href: "/cabinet", label: "영양제함", Icon: BoxIcon },
];

/** 홈 안의 구역으로 바로 가는 메뉴 */
const PAGES = [
  { href: "/", label: "홈" },
  { href: "/products", label: "전체 상품" },
  { href: "/recommend", label: "내 추천" },
  { href: "/ranking", label: "랭킹" },
];
/** 위 메뉴 탭(홈·전체 상품·내 추천·랭킹)이 아닌 화면에는 '< 뒤로'를 둔다 */
const TOP = new Set(PAGES.map((p) => p.href));
/** 이 사이트 안에서 온 화면이면 바로 전 화면으로, 아니면 fallback(기본 홈)으로 */
function useGoBack(path: string, fallback = "/") {
  const router = useRouter();
  return () => {
    const q = new URLSearchParams(window.location.search);
    // 결제·주문을 마치고 온 주문 상세: 결제창으로 되돌아가지 않고 주문 내역으로
    if (path.startsWith("/orders/") && (q.has("placed") || q.has("paid"))) return router.push("/orders");
    let seen = 0;
    try {
      seen = Number(sessionStorage.getItem("oni:pages") || 0);
    } catch {
      /* storage blocked */
    }
    if (seen > 1) router.back();
    else router.push(fallback);
  };
}

function countPage(path: string) {
  try {
    sessionStorage.setItem("oni:pages", String(Number(sessionStorage.getItem("oni:pages") || 0) + 1));
  } catch {
    /* storage blocked */
  }
  return path;
}

/** 헤더가 없는 화면(가입·회원정보 수정)에 두는 '< 뒤로' 버튼 */
export function BackButton({ fallback = "/", className = "" }: { fallback?: string; className?: string }) {
  const path = usePathname();
  useEffect(() => {
    countPage(path);
  }, [path]);
  const back = useGoBack(path, fallback);
  return (
    <button
      type="button"
      onClick={back}
      aria-label="뒤로 가기"
      className={`flex h-11 items-center gap-1 self-start rounded-lg pl-1 pr-2 text-[14.5px] font-medium text-ink-2 hover:bg-soft hover:text-ink-strong ${className}`}
    >
      <ChevronLeft size={20} strokeWidth={2.2} />
      뒤로
    </button>
  );
}

function BackBar({ path }: { path: string }) {
  useEffect(() => {
    countPage(path);
  }, [path]);
  const back = useGoBack(path);
  if (TOP.has(path)) return null;
  return (
    <div className="border-t border-[#f0f2f1]">
      <div className="mx-auto flex max-w-[1240px] items-center px-3 md:px-6">
        <button type="button" onClick={back} aria-label="뒤로 가기" className="flex h-11 items-center gap-1 rounded-lg px-2 text-[14.5px] font-medium text-ink-2 hover:bg-soft hover:text-ink-strong">
          <ChevronLeft size={20} strokeWidth={2.2} />
          뒤로
        </button>
      </div>
    </div>
  );
}

const isActive = (path: string, href: string) => (href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`));

/** 성분으로 바로 찾기 (상단 메뉴 줄·카테고리 버튼). 검색어는 /search 로 간다. */
const SHORTCUTS: { q: string; badge: string; bg: string; fg: string }[] = [
  { q: "마그네슘", badge: "Mg", bg: "#cfd2ee", fg: "#3b3f8f" },
  { q: "루테인", badge: "Lu", bg: "#f6dc8c", fg: "#7a5a00" },
  { q: "콜라겐", badge: "Co", bg: "#f2d9c6", fg: "#8a4a22" },
];
const searchHref = (q: string) => `/search?q=${encodeURIComponent(q)}`;

/** 왼쪽 초록 '카테고리' 버튼: 성분 바로가기 목록. */
function CategoryButton() {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  return (
    <div ref={box} className="relative hidden flex-none md:block">
      {open && (
        <div role="menu" className="absolute left-0 top-full z-50 flex w-56 flex-col rounded-b-xl border border-line-2 bg-white py-2 shadow-[0_12px_32px_rgba(18,32,26,.14)]">
          {SHORTCUTS.map((c) => (
            <Link key={c.q} role="menuitem" href={searchHref(c.q)} onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-4 py-2.5 text-[15px] hover:bg-soft">
              <span className="grid h-6 w-6 place-items-center rounded-full text-[10px] font-extrabold" style={{ background: c.bg, color: c.fg }}>
                {c.badge}
              </span>
              {c.q}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/** 로그인한 회원 메뉴: 어느 화면에서든 마이페이지·주문 내역·로그아웃. */
function AccountMenu() {
  const store = useStore();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-11 items-center gap-1 text-[15px] font-medium text-ink"
      >
        {store.me?.nickname ?? store.me?.name ?? "회원"}님
        <ChevronDown size={16} />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full z-50 mt-1 flex w-48 flex-col rounded-xl border border-line-2 bg-white py-1.5 shadow-[0_12px_32px_rgba(18,32,26,.14)]">
          {[
            ["/my", "마이페이지"],
            ["/orders", "주문 내역"],
            ["/my/reviews", "내 후기"],
            ["/signup", "회원 정보 수정"],
          ].map(([href, label]) => (
            <Link key={href} role="menuitem" href={href} onClick={() => setOpen(false)} className="px-4 py-2.5 text-[15px] hover:bg-soft">
              {label}
            </Link>
          ))}
          <div className="my-1 h-px bg-line" />
          <button
            type="button"
            role="menuitem"
            className="px-4 py-2.5 text-left text-[15px] text-muted hover:bg-soft"
            onClick={async () => {
              setOpen(false);
              await store.logout();
              router.push("/");
            }}
          >
            로그아웃
          </button>
        </div>
      )}
    </div>
  );
}

export default function Header({ withSearch = false }: { withSearch?: boolean }) {
  const path = usePathname();
  const { cart, loggedIn } = useStore();
  return (
    <header className="border-b border-[#eef0ef] bg-white">
      <div className="mx-auto flex max-w-[1240px] items-stretch px-5 md:px-8">
        <div className="flex min-w-0 flex-1 flex-col">
          <nav className="flex flex-wrap items-center gap-5 py-3.5 md:h-[72px] md:flex-nowrap md:gap-7 md:py-0">
            <Link href="/" aria-label="oni 홈" className="flex flex-none items-center">
              <Wordmark height={34} />
            </Link>
            <div className="hidden h-full items-stretch gap-1 self-stretch md:flex">
              {PAGES.map((pg) => {
                const active = isActive(path, pg.href);
                return (
                  <Link
                    key={pg.href}
                    href={pg.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center whitespace-nowrap border-b-[3px] px-3 pt-[3px] text-[15.5px] transition-colors ${
                      active ? "border-ink-strong font-bold text-ink-strong" : "border-transparent font-medium text-ink-2 hover:border-line-2 hover:text-ink-strong"
                    }`}
                  >
                    {pg.label}
                  </Link>
                );
              })}
            </div>
            <div className="flex-1" />
            {/* 실시간 인기 순위: 검색창 바로 왼쪽, 넓은 화면에서만 */}
            <div className="-mr-3 hidden flex-none xl:block">
              <RankTicker />
            </div>
            <div className={`${withSearch ? "order-3 w-full" : "hidden"} md:order-none md:block md:w-[300px] md:flex-none xl:w-[260px]`}>
              <SearchBox compact />
            </div>
            <div className="hidden items-center gap-6 text-[15px] text-ink-2 md:flex">
              {NAV.map(({ href, label, Icon }) => {
                const active = path.startsWith(href);
                const count = href === "/cart" ? cart.length : 0;
                return (
                  <Link
                    key={href}
                    href={href}
                    aria-label={count ? `${label} ${count}개` : label}
                    className={`relative flex min-w-11 flex-col items-center gap-0.5 text-[11.5px] ${active ? "font-bold text-brand-ink" : "text-ink-2 hover:text-ink-strong"}`}
                  >
                    <Icon size={24} strokeWidth={1.6} />
                    {label}
                    {count > 0 && (
                      <span className="absolute -right-1 -top-1.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-accent px-1 text-[10.5px] font-bold text-white">
                        {count}
                      </span>
                    )}
                  </Link>
                );
              })}
              {loggedIn ? (
                <AccountMenu />
              ) : (
                <Link href="/login" className="whitespace-nowrap font-medium text-brand-ink">
                  로그인
                </Link>
              )}
            </div>
            {/* 휴대폰: 상단 오른쪽에 장바구니 */}
            <Link href="/cart" aria-label={`장바구니 ${cart.length}개`} className="relative grid h-11 w-11 place-items-center text-ink md:hidden">
              <CartIcon />
              {cart.length > 0 && (
                <span className="absolute right-0.5 top-0.5 rounded-full bg-brand px-1.5 text-[11px] leading-[18px] text-white">{cart.length}</span>
              )}
            </Link>
          </nav>
          {/* 휴대폰: 메뉴 탭은 로고 아래 한 줄 */}
          <div className="-mx-5 flex gap-1 overflow-x-auto border-t border-[#f0f2f1] px-3 md:hidden">
            {PAGES.map((pg) => {
              const active = isActive(path, pg.href);
              return (
                <Link
                  key={pg.href}
                  href={pg.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex-none border-b-[3px] px-3 py-2.5 text-[14.5px] ${active ? "border-ink-strong font-bold text-ink-strong" : "border-transparent text-ink-2"}`}
                >
                  {pg.label}
                </Link>
              );
            })}
          </div>
        </div>
      </div>
      <BackBar path={path} />
    </header>
  );
}

const TABS = [
  { href: "/", label: "홈", Icon: HomeIcon },
  { href: "/wishlist", label: "관심", Icon: HeartIcon },
  { href: "/cabinet", label: "영양제함", Icon: BoxIcon },
  { href: "/my", label: "MY", Icon: UserIcon },
];

export function MobileTabBar() {
  const path = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-30 flex h-14 border-t border-[#eef0ef] bg-white md:hidden">
      {TABS.map(({ href, label, Icon }) => {
        const active = href === "/" ? path === "/" : path.startsWith(href) || (href === "/my" && (path.startsWith("/orders") || path.startsWith("/login")));
        return (
          <Link
            key={href}
            href={href}
            className={`flex flex-1 flex-col items-center justify-center gap-0.5 text-[11px] ${active ? "font-bold text-brand-ink" : "text-muted"}`}
          >
            <Icon size={22} />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
