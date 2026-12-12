"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { forgetRecent } from "./recent";
import { api, pendingSignup, reauth, token } from "./api";
import type { CabinetOut, Item, Me, Pregnancy, Profile, SignupBody } from "./types";

/**
 * 회원 상태. 저장은 모두 추천 서버의 회원 DB(/me API)에 하고, 여기에는 화면에 보여 줄 사본만 둔다.
 * 브라우저에는 로그인 토큰만 남는다.
 */
export type CabinetEntry = { item: Item; startedAt: string; days: number | null; reorder: boolean; daysLeft: number | null };
export type CartEntry = { item: Item; qty: number };

const toEntry = (c: CabinetOut): CabinetEntry => ({
  item: c.item,
  startedAt: c.started_at,
  days: c.days_per_pack,
  reorder: c.reorder_alert,
  daysLeft: c.days_left,
});

const goLogin = () => {
  window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
};

function useStoreState() {
  const [me, setMe] = useState<Me | null>(null);
  const [cabinet, setCabinet] = useState<CabinetEntry[]>([]);
  const [cart, setCart] = useState<CartEntry[]>([]);
  const [wishlist, setWishlist] = useState<Item[]>([]);
  const [ready, setReady] = useState(false);

  const load = useCallback(async () => {
    if (!token.get()) {
      setMe(null);
      setCabinet([]);
      setCart([]);
      setWishlist([]);
      return;
    }
    try {
      const [m, cab, c, w] = await Promise.all([api.me(), api.cabinet(), api.cart(), api.myWishlist()]);
      setMe(m);
      setCabinet(cab.map(toEntry));
      setCart(c);
      setWishlist(w);
    } catch {
      token.set(null);       // expired or deleted account
      setMe(null);
    }
  }, []);

  useEffect(() => {
    load().finally(() => setReady(true));
  }, [load]);

  // 둘러보기(로그인 전) 요청에도 같은 모양의 프로필을 보낸다. 로그인하면 서버는 DB 값을 쓴다.
  const profile = useMemo<Profile>(
    () => ({
      user_id: me?.model_user_id ?? null,
      name: me?.name ?? null,
      sex: me?.sex ?? null,
      birth: me?.birth_date ?? null,
      allergens: me?.health?.allergens ?? [],
      pregnancy: me?.health?.pregnancy ?? "none",
      vegan: me?.health?.vegan ?? false,
      on_medication: me?.health?.on_medication ?? false,
      taking: cabinet.map((c) => c.item.id),
      taking_ingredients: [],
      goals: me?.goals ?? [],
      health_consent: Boolean(me?.health),
    }),
    [me, cabinet],
  );

  const signedIn = async (t: string) => {
    token.set(t);
    reauth.set(false);
    await load();
  };

  const actions = {
    // 로그인
    loginEmail: async (email: string, password: string) => signedIn((await api.emailLogin(email, password)).token as string),
    /** 가입 화면을 한 번에 보낸다. 이때 처음으로 회원이 생기고 로그인된다. */
    signup: async (b: SignupBody) => {
      const r = await api.signup(b);
      pendingSignup.set(null);
      await signedIn(r.token as string);
    },
    /** 로그인한 회원에게 처음 쓰는 간편로그인을 연결한다. */
    link: async (ticket: string) => {
      setMe(await api.link(ticket));
      pendingSignup.set(null);
    },
    signedIn,
    /** 개발용 소셜 로그인: 이 브라우저마다 고정된 가짜 사용자 번호. 실제 OAuth 를 붙이면 바뀐다. */
    loginDev: async (provider: "kakao" | "naver" | "google", extra: { name?: string; model_user_id?: string; id?: string } = {}) => {
      const key = `supplement-web:dev-${provider}`;
      let id = extra.id ?? localStorage.getItem(key);
      if (!id) {
        id = crypto.randomUUID();
        localStorage.setItem(key, id);
      }
      const r = await api.devSocial(provider, { provider_user_id: id, name: extra.name, model_user_id: extra.model_user_id });
      if (r.token) await signedIn(r.token);      // 가입한 회원. 처음이면 signup_ticket 만 온다
      return r;
    },
    logout: async () => {
      await api.logout().catch(() => {});
      if (me) forgetRecent(me.id);     // 최근 본 상품은 이 브라우저에만: 로그아웃하면 지운다
      token.set(null);
      reauth.set(true);           // 다음 간편로그인은 계정을 다시 확인
      await load();
    },
    withdraw: async () => {
      await api.withdraw();
      token.set(null);
      await load();
    },

    // 회원 정보
    saveBasic: async (b: { name: string | null; nickname?: string | null; email?: string | null; sex: "female" | "male" | null; birth_date: string | null }) =>
      setMe(await api.updateMe(b)),
    saveHealth: async (b: { consent: boolean; allergens: string[]; pregnancy: Pregnancy; vegan: boolean; on_medication: boolean }) =>
      setMe(await api.putHealth(b)),
    saveGoals: async (goals: string[]) => setMe(await api.putGoals(goals)),

    // 영양제함
    addToCabinet: async (item: Item) => {
      if (!me) return goLogin();
      const c = await api.putCabinet(item.id);
      setCabinet((xs) => (xs.some((x) => x.item.id === item.id) ? xs : [...xs, toEntry(c)]));
    },
    removeFromCabinet: async (id: string) => {
      await api.deleteCabinet(id);
      setCabinet((xs) => xs.filter((x) => x.item.id !== id));
    },
    toggleReorder: async (id: string) => {
      const cur = cabinet.find((c) => c.item.id === id);
      const c = await api.putCabinet(id, { reorder_alert: !cur?.reorder });
      setCabinet((xs) => xs.map((x) => (x.item.id === id ? toEntry(c) : x)));
    },
    setDays: async (id: string, days: number | null) => {
      const c = await api.putCabinet(id, { days_per_pack: days });
      setCabinet((xs) => xs.map((x) => (x.item.id === id ? toEntry(c) : x)));
    },

    // 장바구니
    addToCart: async (item: Item, qty = 1) => {
      if (!me) return goLogin();
      const c = await api.putCart(item.id, qty, true);
      setCart((xs) => (xs.some((x) => x.item.id === item.id) ? xs.map((x) => (x.item.id === item.id ? c : x)) : [...xs, c]));
    },
    setQty: async (id: string, qty: number) => {
      const c = await api.putCart(id, Math.min(99, Math.max(1, qty)));
      setCart((xs) => xs.map((x) => (x.item.id === id ? c : x)));
    },
    removeFromCart: async (id: string) => {
      await api.deleteCart(id);
      setCart((xs) => xs.filter((x) => x.item.id !== id));
    },
    /** 주문서에서: 배송지와 함께 주문. 장바구니가 비고, 산 상품은 영양제함으로. */
    placeOrder: async (b: Parameters<typeof api.order>[0]) => {
      const o = await api.order(b);
      await load();
      return o;
    },
    reload: load,

    // 관심
    toggleWish: async (item: Item) => {
      if (!me) return goLogin();
      if (wishlist.some((w) => w.id === item.id)) {
        await api.deleteWish(item.id);
        setWishlist((ws) => ws.filter((w) => w.id !== item.id));
      } else {
        await api.putWish(item.id);
        setWishlist((ws) => [...ws, item]);
      }
    },
    refresh: load,
  };

  return { me, loggedIn: Boolean(me), profile, cabinet, cart, wishlist, ready, ...actions };
}

type Store = ReturnType<typeof useStoreState>;
const Ctx = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const store = useStoreState();
  return <Ctx.Provider value={store}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error("useStore outside StoreProvider");
  return s;
}

/** 남은 일수: 포장 일수를 입력한 영양제만 (서버가 계산). */
export function daysLeft(c: CabinetEntry): number | null {
  return c.daysLeft;
}
