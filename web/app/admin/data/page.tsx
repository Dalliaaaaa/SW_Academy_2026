"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import Header from "@/components/Header";
import { api } from "@/lib/api";
import type { AdminOverview, AdminRows } from "@/lib/types";

const mb = (n: number | null) => (n == null ? "없음" : n > 2 ** 20 ? `${(n / 2 ** 20).toFixed(1)} MB` : `${(n / 1024).toFixed(0)} KB`);
const num = (n: number) => n.toLocaleString("ko-KR");

/** 칸 값 보이기. 리뷰 DB 의 ts(초)는 날짜로. */
function show(col: string, v: unknown) {
  if (v == null) return <i className="text-muted">null</i>;
  if (col === "ts" && typeof v === "number") return `${new Date(v < 1e11 ? v * 1000 : v).toISOString().slice(0, 10)} (${v})`;
  return String(v);
}

/**
 * (개발용) 지금 서버가 쓰는 데이터와 DB 두 개(회원 DB, 아마존 리뷰 DB)의 표·행 수·내용.
 * 서버가 DEV_LOGIN=1 일 때만 열린다. 비밀번호·토큰 해시는 서버에서 가려서 온다.
 */
export default function AdminDataPage() {
  const [ov, setOv] = useState<AdminOverview | null>(null);
  const [error, setError] = useState("");
  const [sel, setSel] = useState<{ db: string; table: string } | null>(null);
  const [rows, setRows] = useState<AdminRows | null>(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.adminOverview().then(setOv).catch((e) => setError(e instanceof Error ? e.message : "불러오지 못했어요"));
  }, []);

  const load = useCallback(async (db: string, table: string, offset = 0, query = "") => {
    setBusy(true);
    try {
      setRows(await api.adminRows(db, table, offset, 50, query));
    } catch (e) {
      setError(e instanceof Error ? e.message : "불러오지 못했어요");
    } finally {
      setBusy(false);
    }
  }, []);

  const open = (db: string, table: string) => {
    setSel({ db, table });
    setQ("");
    load(db, table);
  };

  return (
    <>
      <Header />
      <main className="mx-auto flex w-full max-w-[1200px] flex-col gap-8 px-5 py-8">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-extrabold">데이터·DB 보기</h1>
          <p className="text-sm text-muted">
            개발용 화면이에요 (서버 DEV_LOGIN=1 일 때만). 운영에서는 DEV_LOGIN=0 으로 꺼집니다.
          </p>
        </div>
        {error && <p role="alert" className="rounded-xl bg-warn-bg p-4 text-sm text-warn">{error}</p>}
        {!ov && !error && <p className="text-muted">불러오는 중…</p>}

        {ov && (
          <section className="flex flex-col gap-3" aria-labelledby="sources">
            <h2 id="sources" className="text-lg font-extrabold">서버가 쓰는 데이터</h2>
            <div className="card overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-soft text-xs text-muted">
                  <tr>
                    <th className="px-3 py-2">무엇</th>
                    <th className="px-3 py-2">내용</th>
                    <th className="px-3 py-2">modelVersion</th>
                    <th className="px-3 py-2">위치</th>
                  </tr>
                </thead>
                <tbody>
                  {ov.sources.map((s) => (
                    <tr key={s.name} className="border-t border-line align-top">
                      <td className="whitespace-nowrap px-3 py-2 font-bold">{s.name}</td>
                      <td className="px-3 py-2">{s.detail || "–"}</td>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">{s.version ?? "–"}</td>
                      <td className="break-all px-3 py-2 font-mono text-xs text-muted">{s.path}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {ov.demo_users?.length > 0 && (
              <p className="text-sm text-ink-2">
                데이터셋 계정: {ov.demo_users.map((u) => `${u.nickname} (${u.email})`).join(", ")} ·{" "}
                <Link href="/login" className="font-bold text-brand-ink">로그인 화면</Link>
              </p>
            )}
          </section>
        )}

        {ov?.databases.map((d) => (
          <section key={d.id} className="flex flex-col gap-3" aria-labelledby={`db-${d.id}`}>
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h2 id={`db-${d.id}`} className="text-lg font-extrabold">{d.name}</h2>
              <span className="text-sm text-muted">{d.kind} · {mb(d.size)}</span>
            </div>
            <p className="-mt-2 text-sm text-ink-2">{d.note}</p>
            <p className="-mt-2 break-all font-mono text-xs text-muted">{d.path}</p>
            {d.tables.length === 0 ? (
              <p className="rounded-xl bg-soft p-4 text-sm text-ink-2">
                아직 없어요. 서버를 켤 때 interactions.jsonl 을 찾으면 자동으로 만들어요 (몇 분).
              </p>
            ) : (
              <ul className="grid grid-cols-[repeat(auto-fill,minmax(230px,1fr))] gap-2">
                {d.tables.map((t) => {
                  const active = sel?.db === d.id && sel.table === t.name;
                  return (
                    <li key={t.name}>
                      <button
                        type="button"
                        aria-pressed={active}
                        onClick={() => open(d.id, t.name)}
                        className={`card flex h-full w-full flex-col gap-1 p-3 text-left ${active ? "border-brand" : ""}`}
                      >
                        <span className="flex items-baseline justify-between gap-2">
                          <b className="font-mono text-sm">{t.name}</b>
                          <span className="text-sm font-bold text-brand-ink">{num(t.rows)}행</span>
                        </span>
                        {t.note && <span className="text-xs text-muted">{t.note}</span>}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            {d.build && (
              <details className="text-xs text-muted">
                <summary className="cursor-pointer">만든 기록 (build.json)</summary>
                <pre className="mt-2 overflow-x-auto rounded-xl bg-soft p-3">{JSON.stringify(d.build, null, 2)}</pre>
              </details>
            )}

            {sel?.db === d.id && rows && rows.table === sel.table && (
              <div className="flex flex-col gap-2">
                <form
                  className="flex flex-wrap items-center gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    load(d.id, sel.table, 0, q);
                  }}
                >
                  <b className="font-mono text-sm">{sel.table}</b>
                  <input
                    value={q}
                    onChange={(e) => setQ(e.target.value)}
                    placeholder="아무 칸에서 찾기 (예: 상품 ID, 이메일)"
                    aria-label="표에서 찾기"
                    className="min-h-10 min-w-[240px] flex-1 rounded-[10px] border border-line-2 px-3 text-sm outline-none focus:border-brand"
                  />
                  <button type="submit" className="btn btn-dark" disabled={busy}>찾기</button>
                  <span className="text-sm text-muted">
                    {num(rows.total)}행 중 {rows.total ? num(rows.offset + 1) : 0}–{num(Math.min(rows.offset + rows.limit, rows.total))}
                  </span>
                  <button
                    type="button"
                    className="btn btn-line"
                    disabled={busy || rows.offset === 0}
                    onClick={() => load(d.id, sel.table, Math.max(0, rows.offset - rows.limit), q)}
                  >
                    이전
                  </button>
                  <button
                    type="button"
                    className="btn btn-line"
                    disabled={busy || rows.offset + rows.limit >= rows.total}
                    onClick={() => load(d.id, sel.table, rows.offset + rows.limit, q)}
                  >
                    다음
                  </button>
                </form>
                <div className="card max-h-[560px] overflow-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-soft text-muted">
                      <tr>
                        {rows.columns.map((c) => (
                          <th key={c} className="whitespace-nowrap px-2.5 py-2 font-mono">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.rows.map((r, i) => (
                        <tr key={i} className="border-t border-line align-top">
                          {r.map((v, j) => (
                            <td key={j} className="max-w-[360px] px-2.5 py-1.5">
                              <span className="line-clamp-3 break-words">{show(rows.columns[j], v)}</span>
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>
        ))}
      </main>
    </>
  );
}
