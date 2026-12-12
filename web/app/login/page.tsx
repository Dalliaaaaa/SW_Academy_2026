"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, API_URL, PendingSignup, pendingSignup, PROVIDER_KO, socialStartUrl } from "@/lib/api";
import type { DemoAccount } from "@/lib/types";
import { Wordmark } from "@/components/Icons";
import { useStore } from "@/lib/store";

type ProviderState = Record<string, { configured: boolean; dev_fallback: boolean }>;

/**
 * 로그인. 카카오·네이버·구글은 서버에 키가 설정돼 있으면 실제 로그인 화면으로 가고,
 * 아직 키가 없으면 개발용 로그인으로 대신한다 (/auth/providers 로 확인).
 */
export default function LoginPage() {
  const router = useRouter();
  const store = useStore();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<ProviderState>({});
  // "이미 가입했어요"로 온 경우: 로그인하면 처음 쓴 간편로그인을 이 계정에 연결한다
  const [linking, setLinking] = useState<PendingSignup | null>(null);
  const [linked, setLinked] = useState("");
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);

  useEffect(() => {
    api.meta().then((m) => setDemoAccounts(m.demo_accounts ?? [])).catch(() => {});
  }, []);

  useEffect(() => {
    const p = pendingSignup.get();
    setLinking(p?.link && new URLSearchParams(window.location.search).get("link") ? p : null);
  }, []);

  useEffect(() => {
    fetch(`${API_URL}/auth/providers`)
      .then((r) => r.json())
      .then(setProviders)
      .catch(() => {});
  }, []);

  const nextPath = () => new URLSearchParams(window.location.search).get("next") || linking?.next || "/";

  const after = async () => {
    if (linking) {
      await store.link(linking.ticket);
      setLinked(PROVIDER_KO[linking.provider]);
      return;
    }
    router.push(nextPath());
  };

  const wrap = async (fn: () => Promise<void>) => {
    setError("");
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "로그인하지 못했어요");
    } finally {
      setBusy(false);
    }
  };

  const social = (provider: "kakao" | "naver" | "google") => {
    if (providers[provider]?.configured) {
      const next = new URLSearchParams(window.location.search).get("next") ?? "/";
      window.location.href = socialStartUrl(provider, next);
      return;
    }
    wrap(async () => {
      const r = await store.loginDev(provider);
      if (r.signup_ticket) {        // 처음 온 계정: 실제 로그인과 같은 확인 창으로
        router.push(`/auth/callback#${new URLSearchParams({ signup: r.signup_ticket, provider, next: nextPath() })}`);
        return;
      }
      await after();
    });
  };
  const devOnly = Object.values(providers).some((p) => p.dev_fallback);

  if (linked) {
    return (
      <main className="mx-auto flex max-w-[420px] flex-col items-center gap-4 px-5 py-24 text-center">
        <h1 className="text-xl font-extrabold">{linked} 로그인을 연결했어요</h1>
        <p className="text-muted">다음부터는 {linked}로 바로 로그인할 수 있어요.</p>
        <button type="button" className="btn btn-primary" onClick={() => router.push(nextPath())}>
          계속하기
        </button>
      </main>
    );
  }

  if (store.loggedIn) {
    return (
      <main className="mx-auto flex max-w-[420px] flex-col gap-4 px-5 py-20 text-center">
        <h1 className="text-2xl font-extrabold">{store.me?.name ?? "회원"}님, 로그인되어 있어요</h1>
        <p className="text-sm text-muted">로그인 수단: {store.me?.providers.join(", ")}</p>
        <Link href="/my" className="btn btn-primary">마이페이지</Link>
        <Link href="/signup" className="btn btn-line">회원 정보·유의사항 고치기</Link>
        <button type="button" className="btn btn-dark" onClick={() => store.logout()}>
          로그아웃
        </button>
        <button
          type="button"
          className="min-h-11 text-sm text-muted underline"
          onClick={async () => {
            if (confirm("탈퇴하면 건강 정보, 영양제함, 주문, 리뷰가 모두 지워져요. 탈퇴할까요?")) await store.withdraw();
          }}
        >
          회원 탈퇴
        </button>
      </main>
    );
  }

  return (
    <main className="mx-auto flex max-w-[420px] flex-col gap-6 px-5 py-16">
      <Link href="/" aria-label="oni 홈" className="self-center">
        <Wordmark height={48} />
      </Link>
      {linking ? (
        <div className="flex flex-col gap-2 rounded-2xl bg-mint p-5 text-center">
          <h1 className="text-xl font-extrabold">기존 계정으로 로그인해 주세요</h1>
          <p className="text-[15px] leading-relaxed text-ink-2">
            로그인하면 {PROVIDER_KO[linking.provider]} 로그인이 그 계정에 연결돼요. 다음부터는 {PROVIDER_KO[linking.provider]}로 바로 들어올 수 있어요.
          </p>
          <button
            type="button"
            className="min-h-11 text-sm text-muted underline"
            onClick={() => {
              pendingSignup.set({ ...linking, link: false });
              router.push("/signup");
            }}
          >
            가입한 적이 없어요 · 새로 가입하기
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-2 text-center">
          <h1 className="text-[26px] font-extrabold">3초 만에 시작하기</h1>
          <p className="text-[15px] text-muted">간편로그인 후 가입 정보만 입력하면 끝나요</p>
        </div>
      )}
      <div className="flex flex-col gap-2.5">
        <button type="button" disabled={busy} onClick={() => social("kakao")} className="btn h-[52px] rounded-[14px] bg-[#fee500] text-[#191919]">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="#191919" aria-hidden>
            <path d="M12 4C6.9 4 3 7.1 3 11c0 2.4 1.5 4.5 3.9 5.8L6 20l3.6-2.4c.8.1 1.6.2 2.4.2 5.1 0 9-3.1 9-6.8S17.1 4 12 4z" />
          </svg>
          카카오로 시작하기
        </button>
        <button type="button" disabled={busy} onClick={() => social("naver")} className="btn btn-line h-[52px] rounded-[14px] font-bold text-ink">
          <span className="grid h-5 w-5 place-items-center rounded bg-[#03c75a] text-xs font-extrabold text-white">N</span>
          네이버로 시작하기
        </button>
        <button type="button" disabled={busy} onClick={() => social("google")} className="btn btn-line h-[52px] rounded-[14px] font-bold text-ink">
          <span className="grid h-5 w-5 place-items-center rounded-full border-2 border-[#4a6fd8] text-[11px] font-extrabold text-[#4a6fd8]">G</span>
          Google로 시작하기
        </button>
        {devOnly && (
          <p className="text-center text-xs text-muted">
            키를 설정하지 않은 소셜 버튼은 개발용 로그인으로 동작해요 (README 의 &lsquo;소셜 로그인 설정&rsquo;)
          </p>
        )}
      </div>
      <div className="flex items-center gap-3 text-[13px] text-muted">
        <span className="h-px flex-1 bg-line" />
        또는 이메일로 로그인
        <span className="h-px flex-1 bg-line" />
      </div>
      <form
        className="flex flex-col gap-2.5"
        onSubmit={(e) => {
          e.preventDefault();
          wrap(async () => {
            // 데이터셋 계정을 골랐으면 비밀번호를 폼으로 내지 않고 /auth/demo/{n} 으로 로그인한다.
            // 브라우저(Chrome)가 제출된 비밀번호를 검사해 '유출된 비밀번호'·'저장할까요?' 창을 띄우지 않게,
            // 화면을 떠나기 전에 비밀번호 칸도 비운다.
            const demo = demoAccounts.find((a) => a.email === email && a.password === password);
            if (demo) {
              const r = await api.demoLogin(demo.n);
              setPassword("");
              await store.signedIn(r.token as string);
            } else {
              await store.loginEmail(email, password);
            }
            await after();
          });
        }}
      >
        {demoAccounts.length > 0 && (
          <label className="flex flex-col gap-1.5 text-[13px] text-ink-2">
            데이터셋(아마존) 사용자로 로그인
            <select
              value={demoAccounts.find((a) => a.email === email)?.email ?? ""}
              onChange={(e) => {
                const a = demoAccounts.find((x) => x.email === e.target.value);
                setEmail(a?.email ?? "");
                setPassword(a?.password ?? "");
                setError("");
              }}
              className="field"
            >
              <option value="">직접 입력 (선택 안 함)</option>
              {demoAccounts.map((a) => (
                <option key={a.email} value={a.email}>
                  {a.nickname} · {a.email} · 리뷰 {a.reviews}개
                </option>
              ))}
            </select>
            <span className="text-xs text-muted">
              학습 데이터에서 무작위로 고른 세 명이에요. 고르면 이메일과 비밀번호(계정마다 자동 생성)가 채워져요. 그 사람의 구매·리뷰 기록이 주문
              내역, 리뷰, 영양제함, 관심에 들어 있어요.
            </span>
          </label>
        )}
        <label className="flex flex-col gap-1.5 text-[13px] text-ink-2">
          이메일
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="field" placeholder="name@example.com" autoComplete="email" />
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] text-ink-2">
          비밀번호
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="field"
            placeholder="비밀번호"
            autoComplete={demoAccounts.some((a) => a.email === email) ? "off" : "current-password"}
            data-lpignore={demoAccounts.some((a) => a.email === email) ? "true" : undefined}
          />
        </label>
        {error && (
          <p role="alert" className="text-sm text-warn">
            {error}
          </p>
        )}
        <button type="submit" disabled={busy} className="btn btn-primary mt-1.5 h-[52px] rounded-[14px] text-base">
          로그인
        </button>
      </form>
      <div className="flex justify-center gap-4 text-sm">
        <Link href="/signup" onClick={() => pendingSignup.set(null)} className="flex min-h-11 items-center text-brand-ink">
          이메일로 회원가입
        </Link>
      </div>
      <div className="flex flex-col items-center gap-1 text-[13px] text-muted">
        <Link href="/" className="flex min-h-11 items-center">
          로그인 없이 둘러보기 (인기 영양제만 보여요)
        </Link>
      </div>
      {demoAccounts.length > 0 && (
        <Link href="/admin/data" className="self-center text-xs text-muted underline">
          (개발용) 데이터·DB 보기
        </Link>
      )}
    </main>
  );
}
