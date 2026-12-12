"""상품 목록: 성분·대상 필터, 정렬, 필터 목록(상품이 있는 것만), 인기 순위.

필터는 글자 검색이 아니라 성분 ID(contains_ing)·대상(intended_for)으로 거른다. 그래서 '오메가3'처럼 데이터의
성분 이름("EPA 및 DHA 함유 유지")과 다른 말로 찾아도 빠지지 않는다. 검색어는 띄어쓰기를 무시하고, 흔한 별칭은
성분 ID 로 바꿔 함께 찾는다.
"""

import re
from functools import lru_cache

from .engine import bundle, rec, ref, reviews

# 검색어 별칭 → 성분 ID (띄어쓰기 없이, 소문자)
ALIASES = {
    "오메가3": "omega_3", "오메가": "omega_3", "omega3": "omega_3", "피쉬오일": "omega_3", "어유": "omega_3",
    "유산균": "probiotics", "프로바이오틱": "probiotics", "probiotic": "probiotics",
    "비타민d": "vitamin_d", "비타민c": "vitamin_c", "비타민a": "vitamin_a", "비타민e": "vitamin_e",
    "비타민k": "vitamin_k", "비타민b12": "vitamin_b12", "엽산": "folate", "밀크씨슬": "milk_thistle",
}

# 대상(intended_for) 값 → 화면 이름. 여기 없는 값은 필터에 내지 않는다.
TARGET_NAMES = {
    "adults": "성인", "men": "남성", "women": "여성", "seniors": "시니어", "teens": "청소년",
    "children": "어린이", "kids": "어린이", "infants": "영유아",
    "pregnant and nursing women": "임산부·수유부", "pregnant": "임산부·수유부", "prenatal": "임산부·수유부",
}
SORTS = ("popular", "reviews", "rating", "price_low", "price_high")


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


def _target(v: str) -> str:
    return v.split(":", 1)[1] if v.startswith("target:") else v


@lru_cache(maxsize=1)
def _hay() -> dict[str, str]:
    """상품마다 찾을 글자: 이름, 브랜드, 성분(한/영), 띄어쓰기 없이."""
    out = {}
    for it in bundle.items:
        ings = bundle.contains_ing.get(it.id, set())
        parts = [it.name, *it.many("made_by_brand"), *(ref.ko(i, i) for i in ings), *it.many("contains_ingredient"), *ings]
        out[it.id] = _norm(" ".join(parts))
    return out


@lru_cache(maxsize=1)
def _pop() -> dict[str, float]:
    return {it.id: float(rec._pop_score[it.row]) for it in bundle.items}


def matches(it, q: str = "", ingredient: str = "", target: str = "") -> bool:
    if ingredient and ingredient not in bundle.contains_ing.get(it.id, set()):
        return False
    if target:
        names = {TARGET_NAMES.get(_target(v)) for v in it.many("intended_for")}
        if TARGET_NAMES.get(target, target) not in names:
            return False
    if q:
        nq = _norm(q)
        alias = next((v for k, v in ALIASES.items() if k in nq or nq in k and len(nq) >= 2), None)
        if nq not in _hay()[it.id] and not (alias and alias in bundle.contains_ing.get(it.id, set())):
            return False
    return True


def _key(sort: str):
    pop = _pop()
    if sort == "reviews":
        return lambda it: -reviews.of(it.id).count
    if sort == "rating":
        return lambda it: (-(reviews.of(it.id).avg or 0), -reviews.of(it.id).count)
    if sort in ("price_low", "price_high"):
        sign = 1 if sort == "price_low" else -1

        def k(it):
            usd = rec._price(it.id).get("price_usd")
            return (usd is None, sign * (usd or 0))
        return k
    return lambda it: -pop[it.id]


def find(q: str = "", ingredient: str = "", target: str = "", sort: str = "", offset: int = 0, limit: int = 20):
    """조건에 맞는 상품 (전체 상품 기준으로 정렬한 뒤 자른다). sort 가 없으면 데이터 순서."""
    hits = [it for it in bundle.items if matches(it, q, ingredient, target)]
    if sort in SORTS:
        hits.sort(key=_key(sort))
    return hits[offset:offset + limit], len(hits)


# 필터 칩에 쓰는 짧은 이름 (식약처 원료명이 길거나 낯선 것만)
CHIP_NAMES = {"omega_3": "오메가3", "probiotics": "유산균", "multivitamin": "종합비타민", "iron": "철분",
              "milk_thistle": "밀크씨슬", "coq10": "코엔자임Q10"}


@lru_cache(maxsize=1)
def facets() -> dict:
    """필터 목록: 상품이 있는 성분(많은 순)과 대상. 상품이 하나도 없는 필터는 만들지 않는다."""
    ing_count: dict[str, int] = {}
    for it in bundle.items:
        for i in bundle.contains_ing.get(it.id, set()):
            ing_count[i] = ing_count.get(i, 0) + 1
    ings = [{"id": i, "name": CHIP_NAMES.get(i) or ref.ko(i, i), "count": n} for i, n in ing_count.items() if n > 0 and ref.ko(i, None)]
    ings.sort(key=lambda x: -x["count"])
    tgt: dict[str, int] = {}
    for it in bundle.items:
        for name in {TARGET_NAMES.get(_target(v)) for v in it.many("intended_for")} - {None}:
            tgt[name] = tgt.get(name, 0) + 1
    order = ["성인", "남성", "여성", "시니어", "청소년", "어린이", "영유아", "임산부·수유부"]
    targets = [{"id": n, "name": n, "count": tgt[n]} for n in order if tgt.get(n)]
    return {"ingredients": ings, "targets": targets}
