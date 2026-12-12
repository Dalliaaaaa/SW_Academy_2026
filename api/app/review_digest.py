"""상품 상세의 '리뷰 요약': 리뷰에서 반복되는 주제와 표현을 정리한다.

- 주제: agent_tools.review_summary 와 같은 7개 주제(효과·부작용·맛·냄새·삼키기·크기·가격·포장·배송)를 영어 리뷰에서
  세고, 회원 후기(한국어)는 한국어 단어로 센다. 별점 4~5 = 좋게, 1~2 = 아쉽게.
- 표현: 리뷰에 여러 번 나온 두세 단어 표현(영어)과 단어(한국어)를 많이 나온 순으로. 좋은 리뷰에서 주로 나왔는지도 표시.
같은 상품을 다시 열면 계산해 둔 값을 쓴다 (회원 후기가 늘면 다시 계산).
"""

import re
from collections import Counter
from functools import lru_cache

from . import agent_tools as T

SAMPLE = 400
MIN_READ = 20                     # 이보다 적게 읽었으면 요약하지 않는다

KO_ASPECTS = {
    "효과": ["효과", "좋아졌", "달라졌", "도움", "개선", "덜 피곤", "잘 자"],
    "부작용": ["속쓰림", "속이 쓰", "두통", "설사", "변비", "더부룩", "메스꺼", "울렁", "가려", "알레르기"],
    "맛": ["맛", "달아", "쓴맛", "시큼"],
    "냄새": ["냄새", "비린", "트림"],
    "삼키기·크기": ["삼키", "크기", "알이 커", "알약이 커", "작아서"],
    "가격": ["가격", "비싸", "저렴", "가성비"],
    "포장·배송": ["포장", "배송", "파손", "깨져", "유통기한"],
}

STOP = set("""a an the and or but if so to of in on at for with from by as is are was were be been being it its this that
these those i me my we our you your he she they them their his her im ive dont didnt doesnt cant wont not no yes very
really just also too more most much many some any all one two have has had do does did get got will would could should
can may might than then there here what which who when where how why about after before because into out up down over
again only own same other such each few both well even still back way like product products item bottle bottles pill
pills capsule capsules tablet tablets supplement supplements take taking taken day days week weeks month months year
years time times use used using bought buy order ordered amazon star stars review""".split())
KO_STOP = {"이거", "그냥", "정말", "너무", "진짜", "제품", "상품", "영양제", "먹고", "먹어", "먹는", "먹으", "있어요", "같아요",
           "합니다", "입니다", "했어요", "있습니다", "그리고", "하지만", "조금", "많이", "계속", "아직", "좋아요", "좋습니다",
           "좋고", "좋은", "괜찮아요", "같습니다"}
WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
KO_WORD = re.compile(r"[가-힣]{2,}")


def _phrases_en(texts: list[tuple[int, str]]) -> Counter:
    """리뷰마다 한 번씩만 센 두세 단어 표현 → (리뷰 수, 좋은 리뷰 수)."""
    seen, good = Counter(), Counter()
    for rating, text in texts:
        words = [w.replace("'", "") for w in WORD.findall(text.lower())]
        grams = set()
        for n in (2, 3):
            for i in range(len(words) - n + 1):
                g = words[i:i + n]
                if g[0] in STOP or g[-1] in STOP or any(len(w) < 3 for w in (g[0], g[-1])):
                    continue
                if n == 3 and g[1] not in ("to", "of"):          # 'easy to swallow', 'lack of energy' 만
                    continue
                grams.add(" ".join(g))
        for g in grams:
            seen[g] += 1
            if rating >= 4:
                good[g] += 1
    return seen, good


def _drop_overlaps(items: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """'easy to swallow' 와 'easy swallow' 처럼 겹치는 표현은 많이 나온 하나만."""
    out = []
    for p, n in items:
        if any(p in q or q in p for q, _ in out):
            continue
        out.append((p, n))
    return out


@lru_cache(maxsize=512)
def _amazon(rec_id: int, item_id: str):
    from .engine import rec
    revs = rec.reviews.page(item_id, SAMPLE, 0)
    return [(r.rating, f"{r.title}. {r.text}") for r in revs]


def digest(rec, item_id: str, members: list[tuple[int, str]]) -> dict:
    amazon = _amazon(id(rec), item_id)
    total = rec.reviews.of(item_id).count + len(members)
    read = len(amazon) + len(members)
    if read < MIN_READ:
        return {"total": total, "read": read, "enough": False, "summary": "리뷰가 아직 적어 요약하지 않았어요.",
                "aspects": [], "complaint": None, "phrases": []}

    # 주제: 영어 리뷰 + 한국어 회원 후기
    stats = {a: {"name": a, "mentions": 0, "good": 0, "bad": 0, "good_quote": None, "bad_quote": None} for a in T.ASPECTS}
    for rating, text in amazon:
        for a, pat in T._PATTERNS.items():
            if pat.search(text):
                s = stats[a]
                s["mentions"] += 1
                if rating >= 4:
                    s["good"] += 1
                    s["good_quote"] = s["good_quote"] or T._sentence(text, pat)
                elif rating <= 2:
                    s["bad"] += 1
                    s["bad_quote"] = s["bad_quote"] or T._sentence(text, pat)
    for rating, text in members:
        for a, words in KO_ASPECTS.items():
            if any(w in text for w in words):
                s = stats[a]
                s["mentions"] += 1
                if rating >= 4:
                    s["good"] += 1
                    s["good_quote"] = s["good_quote"] or text[:120]
                elif rating <= 2:
                    s["bad"] += 1
                    s["bad_quote"] = s["bad_quote"] or text[:120]
    floor = max(3, read // 50)
    aspects = sorted((s for s in stats.values() if s["mentions"] >= floor), key=lambda s: -s["mentions"])[:5]
    for s in aspects:
        s["good_pct"] = round(100 * s["good"] / s["mentions"]) if s["mentions"] else 0
    low = [s for s in stats.values() if s["bad"] >= 3]
    complaint = max(low, key=lambda s: s["bad"]) if low else None

    # 반복되는 표현
    seen, good = _phrases_en(amazon)
    floor_p = max(3, read // 60)
    en = _drop_overlaps([(p, n) for p, n in seen.most_common(80) if n >= floor_p])[:8]
    ko_seen, ko_good = Counter(), Counter()
    for rating, text in members:
        for w in set(KO_WORD.findall(text)) - KO_STOP:
            ko_seen[w] += 1
            if rating >= 4:
                ko_good[w] += 1
    ko = [(w, n) for w, n in ko_seen.most_common(6) if n >= 2]
    phrases = [{"text": p, "count": n, "good_pct": round(100 * good[p] / n), "lang": "en"} for p, n in en] + \
              [{"text": w, "count": n, "good_pct": round(100 * ko_good[w] / n), "lang": "ko"} for w, n in ko]
    phrases.sort(key=lambda x: -x["count"])

    top = ", ".join(s["name"] for s in aspects[:3])
    ending = "이에요" if top and "가" <= top[-1] <= "힣" and (ord(top[-1]) - 0xAC00) % 28 else "예요"
    summary = f"리뷰 {total:,}개 중 {read:,}개를 읽었어요." + (f" 많이 이야기한 건 {top}{ending}." if top else "")
    return {"total": total, "read": read, "enough": True, "summary": summary,
            "aspects": [{k: s[k] for k in ("name", "mentions", "good_pct", "good_quote", "bad_quote")} for s in aspects],
            "complaint": {"name": complaint["name"], "count": complaint["bad"]} if complaint else None,
            "phrases": phrases[:10]}
