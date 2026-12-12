"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { Review } from "@/lib/types";

/** 별점 + 글. 새로 쓰기(existing 없음) 또는 고치기. 배송이 끝난 상품만 서버가 받아 준다. */
export default function ReviewForm({
  itemId,
  existing,
  onSaved,
  onCancel,
}: {
  itemId: string;
  existing?: { id: string; rating: number; text: string };
  onSaved: (r: Review) => void;
  onCancel?: () => void;
}) {
  const [rating, setRating] = useState(existing?.rating ?? 5);
  const [text, setText] = useState(existing?.text ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim().length < 5) {
      setError("다섯 글자 이상 써 주세요");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const r = existing
        ? await api.editReview(itemId, existing.id, { rating, text })
        : await api.addReview(itemId, { rating, text });
      onSaved(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "저장하지 못했어요");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={save} className="flex flex-col gap-3 rounded-xl bg-panel p-4">
      <fieldset className="flex items-center gap-1">
        <legend className="mb-1.5 text-sm font-bold">별점</legend>
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            aria-label={`${n}점`}
            aria-pressed={rating === n}
            onClick={() => setRating(n)}
            className={`grid h-11 w-11 place-items-center text-[26px] leading-none ${n <= rating ? "text-[#f5a524]" : "text-[#d3d6d4]"}`}
          >
            ★
          </button>
        ))}
        <span className="ml-2 text-sm text-muted">{rating}점</span>
      </fieldset>
      <label className="flex flex-col gap-1.5 text-sm font-bold">
        후기
        <textarea
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setError("");
          }}
          rows={3}
          maxLength={1000}
          placeholder="드셔 보니 어떠셨나요? 먹기 편한지, 효과를 느꼈는지 알려 주세요."
          className="field min-h-[88px] py-2.5 font-normal"
        />
      </label>
      {error && (
        <p role="alert" className="text-[13px] text-warn">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className="btn btn-primary">
          {existing ? "고치기" : "후기 올리기"}
        </button>
        {onCancel && (
          <button type="button" className="btn btn-line" onClick={onCancel}>
            취소
          </button>
        )}
      </div>
    </form>
  );
}
