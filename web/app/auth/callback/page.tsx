"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { SERVICE_NAME } from "@/components/Header";
import { api, PendingSignup, pendingSignup, PROVIDER_KO, reauth, token } from "@/lib/api";
import { useStore } from "@/lib/store";
import type { SocialProvider } from "@/lib/types";

const ERRORS: Record<string, string> = {
  access_denied: "로그인을 취소했거나 동의하지 않았어요.",
  invalid_state: "로그인 시간이 지났거나 잘못된 요청이에요. 다시 시도해 주세요.",
  provider_error: "로그인 서비스와 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.",
};

type View =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "new"; pending: PendingSignup; existing?: string | null }   // 처음 온 간편로그인 계정 → 가입할지 묻기
  | { kind: "linked"; provider: SocialProvider; next: string };

/**
 * 카카오·네이버·구글 로그인이 끝나면 추천 서버가 여기로 보낸다.
 *  - 가입한 회원:  #token=…&next=/cart        → 로그인하고 원래 가던 곳으로
 *  - 처음 온 계정: #signup=…&provider=kakao   → 회원은 아직 없다. "새로 가입할까요?"를 묻는다
 */
export default function AuthCallback() {
  const router = useRouter();
  const store = useStore();
  const [view, setView] = useState<View>({ kind: "loading" });
  const [busy, setBusy] = useState(false);
  // 개발 모드(React StrictMode)는 이 effect 를 두 번 돌린다. 첫 번째가 주소의 값을 지우므로 한 번만 처리한다.
  const handled = useRef(false);

  useEffect(() => {
    if (handled.current) return;
    handled.current = true;
    const p = new URLSearchParams(window.location.hash.slice(1));
    history.replaceState(null, "", window.location.pathname);      // 주소창에서 토큰·대기표 지우기
    const err = p.get("error");
    const next = p.get("next") || "/";
    const ticket = p.get("signup");
    const provider = p.get("provider") as SocialProvider | null;

    if (!err) reauth.set(false);          // 계정을 다시 확인하고 돌아왔다
    if (ticket && provider && PROVIDER_KO[provider]) {
      const pending = { ticket, provider, next };
      pendingSignup.set(pending);
      setView({ kind: "new", pending });
      // 같은 이메일로 가입한 회원이 있으면 (1번 경우) 가린 이메일로 안내한다. 연결은 그 계정으로 로그인해야만.
      api
        .signupTicket(ticket)
        .then((t) => t.existing && setView({ kind: "new", pending, existing: t.existing }))
        .catch(() => {});
      return;
    }
    const t = p.get("token");
    if (err || !t) {
      setView({ kind: "error", message: ERRORS[err ?? ""] ?? `로그인하지 못했어요.${err ? ` (${err})` : ""}` });
      return;
    }
    token.set(t);
    const linking = pendingSignup.get();
    store
      .refresh()
      .then(async () => {
        // "이미 가입했어요"를 골라 기존 계정(다른 간편로그인)으로 들어온 경우: 처음 쓴 간편로그인을 연결
        if (linking?.link) {
          await store.link(linking.ticket);
          setView({ kind: "linked", provider: linking.provider, next });
          return;
        }
        router.replace(next);
      })
      .catch((e) => setView({ kind: "error", message: e instanceof Error ? e.message : "로그인하지 못했어요." }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (view.kind === "loading") {
    return <p className="px-5 py-24 text-center text-muted">로그인하는 중…</p>;
  }

  if (view.kind === "error") {
    return (
      <main className="mx-auto flex max-w-[420px] flex-col items-center gap-4 px-5 py-24 text-center">
        <h1 className="text-xl font-extrabold">로그인하지 못했어요</h1>
        <p className="text-muted">{view.message}</p>
        <Link href="/login" className="btn btn-primary">다시 로그인</Link>
      </main>
    );
  }

  if (view.kind === "linked") {
    return (
      <main className="mx-auto flex max-w-[420px] flex-col items-center gap-4 px-5 py-24 text-center">
        <h1 className="text-xl font-extrabold">{PROVIDER_KO[view.provider]} 로그인을 연결했어요</h1>
        <p className="text-muted">다음부터는 {PROVIDER_KO[view.provider]}로 바로 로그인할 수 있어요.</p>
        <button type="button" className="btn btn-primary" onClick={() => router.replace(view.next)}>
          계속하기
        </button>
      </main>
    );
  }

  const { pending } = view;
  const who = PROVIDER_KO[pending.provider];

  const cancel = async () => {
    setBusy(true);
    await api.cancelSignup(pending.ticket).catch(() => {});
    pendingSignup.set(null);
    router.replace("/");
  };

  // 이미 로그인한 회원이 처음 쓰는 간편로그인으로 들어온 경우: 지금 계정에 연결할지만 묻는다
  if (store.ready && store.loggedIn) {
    return (
      <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
        <section role="dialog" aria-modal="true" aria-labelledby="new-title" className="flex w-full max-w-[420px] flex-col gap-4 rounded-2xl border border-line-2 bg-white p-7 text-center">
          <h1 id="new-title" className="text-xl font-extrabold">지금 계정에 {who} 로그인을 연결할까요?</h1>
          <p className="text-[15px] leading-relaxed text-muted">
            {store.me?.name ?? "회원"}님 계정에 연결하면 다음부터 {who}로도 로그인할 수 있어요.
          </p>
          <button
            type="button"
            disabled={busy}
            className="btn btn-primary h-[52px] rounded-[14px]"
            onClick={async () => {
              setBusy(true);
              try {
                await store.link(pending.ticket);
                setView({ kind: "linked", provider: pending.provider, next: pending.next });
              } catch (e) {
                setView({ kind: "error", message: e instanceof Error ? e.message : "연결하지 못했어요." });
              }
            }}
          >
            연결하기
          </button>
          <button type="button" disabled={busy} className="min-h-11 text-sm text-muted underline" onClick={cancel}>
            연결하지 않기
          </button>
        </section>
      </main>
    );
  }

  if (view.existing) {
    return (
      <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
        <section role="dialog" aria-modal="true" aria-labelledby="new-title" className="flex w-full max-w-[420px] flex-col gap-4 rounded-2xl border border-line-2 bg-white p-7">
          <span className="self-start rounded-full bg-mint px-3 py-1 text-[13px] font-bold text-brand-ink">이미 가입한 계정이 있어요</span>
          <h1 id="new-title" className="text-[22px] font-extrabold leading-snug">
            {view.existing}
            <br />
            계정에 {who}를 연결할까요?
          </h1>
          <p className="text-[15px] leading-relaxed text-ink-2">
            그 계정으로 한 번 로그인하면 본인 확인이 되고, 다음부터는 {who}로 바로 들어올 수 있어요.
          </p>
          <button
            type="button"
            disabled={busy}
            className="btn btn-primary h-[52px] rounded-[14px] text-base"
            onClick={() => {
              pendingSignup.set({ ...pending, link: true });
              router.push("/login?link=1");
            }}
          >
            기존 계정으로 로그인해 연결
          </button>
          <button type="button" disabled={busy} className="btn btn-line h-[52px] rounded-[14px]" onClick={() => router.push("/signup")}>
            제 계정이 아니에요 · 새로 가입
          </button>
          <button type="button" disabled={busy} className="min-h-11 text-sm text-muted underline" onClick={cancel}>
            취소
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="flex min-h-[70vh] items-center justify-center px-5 py-16">
      <section role="dialog" aria-modal="true" aria-labelledby="new-title" className="flex w-full max-w-[420px] flex-col gap-4 rounded-2xl border border-line-2 bg-white p-7">
        <span className="self-start rounded-full bg-mint px-3 py-1 text-[13px] font-bold text-brand-ink">처음 오셨어요</span>
        <h1 id="new-title" className="text-[22px] font-extrabold leading-snug">
          이 {who} 계정은 아직
          <br />
          {SERVICE_NAME} 회원이 아니에요
        </h1>
        <p className="text-[15px] leading-relaxed text-ink-2">
          {who} 계정으로 새로 가입할까요? 가입 화면에서 정보를 모두 입력해야 가입이 끝나요.
          <br />
          <span className="text-muted">중간에 나가면 아무 정보도 저장되지 않아요.</span>
        </p>
        <button type="button" disabled={busy} className="btn btn-primary h-[52px] rounded-[14px] text-base" onClick={() => router.push("/signup")}>
          새로 가입하기
        </button>
        <button
          type="button"
          disabled={busy}
          className="btn btn-line h-[52px] rounded-[14px]"
          onClick={() => {
            pendingSignup.set({ ...pending, link: true });
            router.push("/login?link=1");
          }}
        >
          이미 가입했어요 · 기존 계정에 연결
        </button>
        <button type="button" disabled={busy} className="min-h-11 text-sm text-muted underline" onClick={cancel}>
          가입하지 않기
        </button>
      </section>
    </main>
  );
}
