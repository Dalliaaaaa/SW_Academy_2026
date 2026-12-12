"use client";

/**
 * 최근 본 상품 (이 브라우저에만, 회원마다 따로, 최대 10개).
 * AI 도우미에게 같이 보내서 "방금 전 상품이랑 지금 상품 뭐가 달라?"를 알아듣게 한다.
 */
const MAX = 10;
const key = (who: string) => `oni:recent:${who}`;
const EVENT = "oni:recent";

export function getRecent(who: string): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(key(who)) ?? "[]");
    return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, MAX) : [];
  } catch {
    return [];
  }
}

export function pushRecent(who: string, id: string) {
  const next = [id, ...getRecent(who).filter((x) => x !== id)].slice(0, MAX);
  try {
    localStorage.setItem(key(who), JSON.stringify(next));
    window.dispatchEvent(new Event(EVENT));
  } catch {
    /* storage blocked */
  }
}

export function forgetRecent(who: string) {
  try {
    localStorage.removeItem(key(who));
  } catch {
    /* ignore */
  }
}

export const RECENT_EVENT = EVENT;
