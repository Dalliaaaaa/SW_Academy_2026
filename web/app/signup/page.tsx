"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { BackButton } from "@/components/Header";
import Steps from "@/components/Steps";
import { api, PendingSignup, pendingSignup, PROVIDER_KO } from "@/lib/api";
import { useStore } from "@/lib/store";
import type { Option, Pregnancy } from "@/lib/types";

const FALLBACK_ALLERGENS: Option[] = [
  { id: "shellfish", name: "갑각류" },
  { id: "fish", name: "생선" },
  { id: "bee", name: "꿀·벌 제품" },
  { id: "soy", name: "대두" },
  { id: "milk", name: "우유" },
  { id: "tree_nut", name: "견과류" },
  { id: "gluten", name: "글루텐" },
];

const PREGNANCY: [Pregnancy, string][] = [
  ["none", "해당 없음"],
  ["planning", "임신 준비 중"],
  ["pregnant", "임신 중"],
  ["lactating", "수유 중"],
];

type Form = {
  agree: boolean;
  nickname: string;
  email: string;
  password: string;
  name: string;
  sex: "female" | "male" | null;
  birth: string;
  consent: boolean;
  allergens: string[];
  pregnancy: Pregnancy;
  vegan: boolean;
  on_medication: boolean;
};

const EMPTY: Form = {
  agree: false,
  nickname: "",
  email: "",
  password: "",
  name: "",
  sex: null,
  birth: "",
  consent: false,
  allergens: [],
  pregnancy: "none",
  vegan: false,
  on_medication: false,
};

/**
 * 가입 1단계. 여기서 낸 정보가 한 번에 서버로 가야 회원이 생긴다 (중간에 나가면 아무것도 저장되지 않음).
 *  - 이메일 가입: 이메일 + 비밀번호
 *  - 간편로그인으로 처음 온 사람: 가입 대기표 + 연락용 이메일 (비밀번호 없음)
 *  - 로그인한 회원: 같은 화면으로 정보 고치기
 */
export default function SignupStep1() {
  const router = useRouter();
  const store = useStore();
  const [allergens, setAllergens] = useState<Option[]>(FALLBACK_ALLERGENS);
  const [form, setForm] = useState<Form>(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [social, setSocial] = useState<PendingSignup | null>(null);    // 간편로그인으로 가입 중
  const [expired, setExpired] = useState(false);
  const [fromProvider, setFromProvider] = useState<Set<string>>(new Set());   // 간편로그인에서 받아 미리 채운 칸
  const [nickOk, setNickOk] = useState(true);

  useEffect(() => {
    const p = pendingSignup.get();
    if (!p || p.link) return;
    api
      .signupTicket(p.ticket)
      .then((t) => {
        setSocial(p);
        const got = new Set<string>();
        setForm((f) => {
          const n = { ...f };
          if (t.name && !f.name) (n.name = t.name), got.add("name");
          if (t.nickname && !f.nickname) (n.nickname = t.nickname.replace(/[^가-힣A-Za-z0-9_]/g, "").slice(0, 12)), got.add("nickname");
          if (t.email && !f.email) (n.email = t.email), got.add("email");
          if (t.sex && !f.sex) (n.sex = t.sex), got.add("sex");
          if (t.birth_date && !f.birth) (n.birth = t.birth_date), got.add("birth");
          return n;
        });
        setFromProvider(got);
      })
      .catch(() => {
        pendingSignup.set(null);
        setExpired(true);
      });
  }, []);

  useEffect(() => {
    api.meta().then((m) => m.allergens.length && setAllergens(m.allergens)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!store.ready || !store.me) return;
    const m = store.me;
    setForm({
      ...EMPTY,
      agree: true,
      email: m.email ?? "",
      name: m.name ?? "",
      nickname: m.nickname ?? "",
      sex: m.sex,
      birth: m.birth_date ?? "",
      consent: Boolean(m.health),
      allergens: m.health?.allergens ?? [],
      pregnancy: m.health?.pregnancy ?? "none",
      vegan: m.health?.vegan ?? false,
      on_medication: m.health?.on_medication ?? false,
    });
  }, [store.ready, store.me]);

  const set = (p: Partial<Form>) => setForm((f) => ({ ...f, ...p }));
  const tag = (k: string) =>
    social && fromProvider.has(k) ? (
      <span className="ml-1.5 rounded bg-mint px-1.5 py-0.5 text-[11px] font-bold text-brand-ink">{PROVIDER_KO[social.provider]}에서 가져옴</span>
    ) : null;
  const toggle = (id: string) =>
    set({ allergens: form.allergens.includes(id) ? form.allergens.filter((a) => a !== id) : [...form.allergens, id] });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    if (!nickOk) {
      setError("닉네임을 확인해 주세요");
      return;
    }
    const health = {
      consent: form.consent,
      allergens: form.allergens,
      pregnancy: form.pregnancy,
      vegan: form.vegan,
      on_medication: form.on_medication,
    };
    try {
      const editing = store.loggedIn;
      if (editing) {
        await store.saveBasic({ name: form.name || null, nickname: form.nickname || null, email: form.email || null, sex: form.sex, birth_date: form.birth || null });
        await store.saveHealth(health);
      } else {
        if (!form.agree) throw new Error("필수 약관에 동의해 주세요");
        await store.signup({
          ticket: social?.ticket ?? null,
          email: form.email,
          password: social ? null : form.password,
          agree_terms: form.agree,
          name: form.name,
          nickname: form.nickname.trim(),
          sex: form.sex,
          birth_date: form.birth || null,
          health,
        });
      }
      router.push(editing ? "/signup/supplements" : "/signup/supplements?new=1");   // new=1: 막 가입한 회원
    } catch (err) {
      setError(err instanceof Error ? err.message : "저장하지 못했어요");
    } finally {
      setBusy(false);
    }
  };

  const off = !form.consent;

  return (
    <main className="mx-auto flex max-w-[560px] flex-col gap-7 px-5 pb-14 pt-6">
      <BackButton fallback={store.loggedIn ? "/my" : "/login"} className="-mb-3 -ml-1" />
      <Steps step={1} />
      <div className="flex flex-col gap-2">
        <span className="text-sm font-bold text-brand-ink">1 / 2 · 기본 정보</span>
        {store.loggedIn ? (
          <h1 className="text-[26px] font-extrabold leading-snug">회원정보 수정</h1>
        ) : (
          <h1 className="text-[26px] font-extrabold leading-snug">
            나에게 맞는 영양제를 고르려면
            <br />몇 가지가 필요해요
          </h1>
        )}
      </div>
      {expired && !store.loggedIn && (
        <p role="alert" className="rounded-xl bg-warn-bg p-4 text-sm leading-relaxed text-warn">
          간편로그인 후 30분이 지나 가입이 취소됐어요. <Link href="/login" className="font-bold underline">다시 로그인</Link>하거나 아래에서 이메일로 가입하세요.
        </p>
      )}
      {social && !store.loggedIn && (
        <div className="flex flex-col gap-1.5 rounded-xl bg-mint p-4 text-sm leading-relaxed">
          <b className="text-[15px] text-brand-ink">{PROVIDER_KO[social.provider]} 계정으로 가입 중이에요</b>
          <span className="text-ink-2">아래 정보를 입력하고 [가입하고 다음]을 눌러야 가입이 끝나요. 중간에 나가면 저장되지 않아요.</span>
          <button
            type="button"
            className="self-start text-muted underline"
            onClick={() => {
              api.cancelSignup(social.ticket).catch(() => {});
              pendingSignup.set(null);
              setSocial(null);
            }}
          >
            {PROVIDER_KO[social.provider]} 대신 이메일로 가입할게요
          </button>
        </div>
      )}
      <form className="flex flex-col gap-6" onSubmit={submit}>
        {store.ready && (
          <label className="flex flex-col gap-2 text-[15px] font-bold">
            <span>
              이메일{tag("email")}
              {(social || store.loggedIn) && <span className="ml-1.5 text-[13px] font-normal text-muted">재구매 알림·공지 받을 주소</span>}
            </span>
            <input type="email" required autoComplete="email" className="field font-normal" value={form.email} onChange={(e) => set({ email: e.target.value })} />
          </label>
        )}
        {store.ready && !store.loggedIn && !social && (
          <label className="flex flex-col gap-2 text-[15px] font-bold">
            비밀번호 <span className="text-[13px] font-normal text-muted">8자 이상</span>
            <input type="password" required minLength={8} autoComplete="new-password" className="field font-normal" value={form.password} onChange={(e) => set({ password: e.target.value })} />
          </label>
        )}
        <label className="flex flex-col gap-2 text-[15px] font-bold">
          <span>이름{tag("name")}</span>
          <input required className="field font-normal" value={form.name} onChange={(e) => set({ name: e.target.value })} />
        </label>
        <NicknameField value={form.nickname} onChange={(nickname) => set({ nickname })} tag={tag("nickname")} onValid={setNickOk} />
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-[15px] font-bold">성별{tag("sex")}</legend>
          <div className="grid grid-cols-2 gap-2">
            {(
              [
                ["female", "여성"],
                ["male", "남성"],
              ] as const
            ).map(([v, label]) => (
              <button key={v} type="button" aria-pressed={form.sex === v} onClick={() => set({ sex: v })} className="chip h-12 justify-center rounded-xl">
                {label}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="flex flex-col gap-2 text-[15px] font-bold">
          <span>생년월일{tag("birth")}</span>
          <input type="date" className="field font-normal" value={form.birth} onChange={(e) => set({ birth: e.target.value })} />
        </label>

        <div className="h-px bg-line" />
        <div className="flex flex-col gap-1">
          <h2 className="text-[19px] font-extrabold">유의사항</h2>
          <p className="text-sm text-muted">해당하는 것만 고르세요. 추천에서 빼거나 주의 표시를 붙이는 데 써요.</p>
        </div>
        <label className="flex items-start gap-2.5 rounded-xl bg-panel p-3.5 text-sm leading-relaxed">
          <input type="checkbox" checked={form.consent} onChange={(e) => set({ consent: e.target.checked })} className="mt-0.5 h-5 w-5 flex-none accent-brand" />
          <span>
            <b>[선택] 건강 정보 수집·이용 동의</b>
            <br />
            <span className="text-muted">
              알레르기·임신 여부 등은 민감정보라 동의해야 저장해요. 추천과 주의 표시에만 쓰고, 동의를 끄면 바로 지워요.
            </span>
          </span>
        </label>
        <fieldset disabled={off} className={off ? "opacity-50" : ""}>
          <legend className="mb-2.5 text-[15px] font-bold">알레르기</legend>
          <div className="flex flex-wrap gap-2">
            {allergens.map((a) => (
              <button key={a.id} type="button" aria-pressed={form.allergens.includes(a.id)} onClick={() => toggle(a.id)} className="chip rounded-xl">
                {a.name}
              </button>
            ))}
          </div>
        </fieldset>
        <fieldset disabled={off} className={off ? "opacity-50" : ""}>
          <legend className="mb-2.5 text-[15px] font-bold">임신·수유</legend>
          <div className="flex flex-wrap gap-2">
            {PREGNANCY.map(([v, label]) => (
              <button key={v} type="button" aria-pressed={form.pregnancy === v} onClick={() => set({ pregnancy: v })} className="chip rounded-xl">
                {label}
              </button>
            ))}
          </div>
        </fieldset>
        <fieldset disabled={off} className={off ? "opacity-50" : ""}>
          <legend className="mb-2.5 text-[15px] font-bold">그 밖에</legend>
          <div className="flex flex-wrap gap-2">
            <button type="button" aria-pressed={form.vegan} onClick={() => set({ vegan: !form.vegan })} className="chip rounded-xl">
              비건
            </button>
            <button type="button" aria-pressed={form.on_medication} onClick={() => set({ on_medication: !form.on_medication })} className="chip rounded-xl">
              복용 중인 약이 있어요
            </button>
          </div>
        </fieldset>
        {store.ready && !store.loggedIn && (
          <>
            <div className="h-px bg-line" />
            <label className="flex items-start gap-2.5 rounded-xl border border-line-2 p-3.5 text-sm leading-relaxed">
              <input type="checkbox" required checked={form.agree} onChange={(e) => set({ agree: e.target.checked })} className="mt-0.5 h-5 w-5 flex-none accent-brand" />
              <span>
                <b>[필수] 이용약관과 개인정보 수집·이용에 동의해요</b>
                <br />
                <span className="text-muted">이름·이메일·성별·생년월일을 회원 관리와 추천에 써요. 탈퇴하면 바로 지워요.</span>
              </span>
            </label>
          </>
        )}
        {error && (
          <p role="alert" className="text-sm text-warn">
            {error}
          </p>
        )}
        <button type="submit" disabled={busy} className="btn btn-primary h-[54px] rounded-[14px] text-base">
          {store.loggedIn ? "다음" : "가입하고 다음"}
        </button>
      </form>
    </main>
  );
}


/** 닉네임 칸: 입력을 멈추면 바로 쓸 수 있는지 확인한다 (2~12자 한글·영문·숫자·_, 중복 불가). */
function NicknameField({
  value,
  onChange,
  tag,
  onValid,
}: {
  value: string;
  onChange: (v: string) => void;
  tag: React.ReactNode;
  onValid: (ok: boolean) => void;
}) {
  const [state, setState] = useState<{ ok: boolean; msg: string } | null>(null);

  useEffect(() => {
    const v = value.trim();
    if (!v) {
      setState(null);
      onValid(false);
      return;
    }
    if (!/^[가-힣A-Za-z0-9_]{2,12}$/.test(v)) {
      setState({ ok: false, msg: "2~12자의 한글·영문·숫자·밑줄(_)만 쓸 수 있어요" });
      onValid(false);
      return;
    }
    const t = setTimeout(() => {
      api
        .nicknameCheck(v)
        .then((r) => {
          setState({ ok: r.ok, msg: r.ok ? "쓸 수 있는 닉네임이에요" : (r.reason ?? "쓸 수 없는 닉네임이에요") });
          onValid(r.ok);
        })
        .catch(() => onValid(true));
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <label className="flex flex-col gap-2 text-[15px] font-bold">
      <span>
        닉네임{tag}
        <span className="ml-1.5 text-[13px] font-normal text-muted">후기에 이름 대신 보여요</span>
      </span>
      <input
        required
        maxLength={12}
        autoComplete="nickname"
        aria-invalid={state ? !state.ok : undefined}
        aria-describedby="nick-msg"
        className="field font-normal"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      <span id="nick-msg" role="status" className={`text-[13px] font-normal ${state?.ok ? "text-brand-ink" : "text-warn"}`}>
        {state?.msg ?? ""}
      </span>
    </label>
  );
}
