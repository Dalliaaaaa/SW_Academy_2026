"""Scores from the model (or a stand-in for people the model does not know) plus the rules."""

import numpy as np

from . import config
from .bundle import Bundle, Item
from .reference import Reference
from .reviews import DatasetReviews
from .rules import Context, Rules, context_from, josa, with_
from .schemas import IngredientOut, ItemOut, Note, Profile, Rec


class Recommender:
    def __init__(self, bundle: Bundle, ref: Reference, reviews: DatasetReviews | None = None, images=None):
        self.b, self.ref = bundle, ref
        self.reviews = reviews or DatasetReviews()
        self.images = images                    # images.ItemImages: 아마존 대표 이미지 주소
        self.rules = Rules(bundle, ref)
        pop = bundle.popularity
        self._pop_score = (pop - pop.mean()) / (pop.std() or 1.0)
        e = bundle.item_emb
        self._unit_emb = e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)

    # ---------- scores ----------
    def scores(self, profile: Profile, seed_items: list[str]) -> tuple[np.ndarray, str]:
        """Model score for a known user; else similarity to what they take (기타 1-7); else popularity."""
        b = self.b
        if profile.user_id in b.user_row:
            return b.item_emb @ b.user_emb[b.user_row[profile.user_id]], "model"
        rows = [b.by_id[i].row for i in seed_items if i in b.by_id]
        if rows:
            v = b.item_emb[rows].mean(axis=0)
            return b.item_emb @ v + 0.1 * self._pop_score, "similar"
        return self._pop_score.copy(), "popular"

    def similar_to(self, item_ids: list[str], use_text: bool = False) -> np.ndarray:
        """Cosine to the mean of the given items. use_text mixes in the item profile text vectors (TEXT_ITEM_DIR):
        they know items by what they are, so items with few purchases still find their look-alikes."""
        rows = [self.b.by_id[i].row for i in item_ids if i in self.b.by_id]
        if not rows:
            return self._pop_score.copy()
        s = self._unit_emb @ self._unit_emb[rows].mean(axis=0)
        t = self.b.item_text
        if use_text and t is not None:
            w = config.TEXT_SIMILAR_WEIGHT
            s = (1 - w) * s + w * (t @ t[rows].mean(axis=0))
        return s

    # ---------- lists ----------
    def recommend(self, profile: Profile, goals=(), extra_owned=(), limit=10) -> tuple[list[Rec], str]:
        ctx = context_from(profile, self.b, extra_owned=extra_owned, goals=goals)
        s, source = self.scores(profile, ctx.owned)
        return self._out(self.rules.apply(s, ctx, limit)), source

    def pairs(self, item_id: str, profile: Profile, limit=8) -> list[Rec]:
        """상품 상세 "함께 먹으면 좋은" (rules 10-12): similar-purchase scores + the viewing item."""
        ctx = context_from(profile, self.b, viewing=item_id)
        s = self.similar_to([item_id]) * 0.5
        if profile.user_id in self.b.user_row:
            s = s + 0.5 * (self.scores(profile, [])[0])
        return self._out(self.rules.apply(s, ctx, limit))

    def ranking(self, limit=10) -> list[Rec]:
        ctx = Context()
        return self._out(self.rules.apply(self._pop_score.copy(), ctx, limit, owned_excluded=False))

    def similar_items(self, item_ids: list[str], profile: Profile, limit=8) -> list[Rec]:
        ctx = context_from(profile, self.b)
        ctx.owned = []                                   # 관심 상품과 비슷한 상품: no complement logic
        s = self.similar_to(item_ids, use_text=True)
        for i in item_ids:
            if i in self.b.by_id:
                s[self.b.by_id[i].row] = -1e9
        return self._out(self.rules.apply(s, ctx, limit))

    # ---------- per-item notes (관심 AI 코멘트, 장바구니 알림, 상세) ----------
    def item_notes(self, item_id: str, profile: Profile, extra_owned=()) -> list[Note]:
        b, ref, rules = self.b, self.ref, self.rules
        it = b.by_id[item_id]
        ctx = context_from(profile, b, extra_owned=[i for i in extra_owned if i != item_id])
        ctx.owned = [i for i in ctx.owned if i != item_id]
        owned = [b.by_id[i] for i in ctx.owned]
        owned_mains = {rules.main(o.id) for o in owned} - {None} | ctx.owned_ingredients
        owned_contains = set().union(*(b.contains_ing.get(o.id, set()) for o in owned)) | ctx.owned_ingredients
        main, ings = rules.main(item_id), b.contains_ing.get(item_id, set())
        notes: list[Note] = []

        if ings & (rules.blocked | rules.drugs):
            notes.append(Note(kind="caution", level="warn", text="국내에서 건강기능식품으로 살 수 없는 성분이 들어 있어요"))
        hit = rules.allergens_of(it) & ctx.allergens
        if hit:
            names = ", ".join(ref.allergen_names.get(a, a) for a in sorted(hit))
            notes.append(Note(kind="caution", level="warn", text=f"{names} 알레르기를 등록하셨어요. 원료를 확인해 주세요."))
        if main and main in owned_mains:
            src = next((o.name for o in owned if rules.main(o.id) == main), None)
            notes.append(Note(kind="caution", level="warn",
                              text=f"이미 {josa(ref.ko(main, main), '을', '를')} 드시고 있어요" + (f" ({src})" if src else "") + "."))
        else:
            other = ings & owned_contains
            if other:
                notes.append(Note(kind="caution", level="warn",
                                  text=f"드시는 영양제에도 {josa(', '.join(ref.ko(i, i) for i in sorted(other)), '이', '가')} 들어 있어요. 하루 합계를 확인해 보세요."))
        goes = rules.complements_of(owned_mains)
        if main and main in goes:
            notes.append(Note(kind="reason", level="good",
                              text=f"드시는 {with_(ref.ko(goes[main]))} 함께 먹으면 좋은 성분이에요."))
        goal_names = [ref.goals.get(g, g) for g in profile.goals if main in ref.goal_ingredients.get(g, set())]
        if goal_names:
            notes.append(Note(kind="reason", level="good", text=f"{goal_names[0]} 목표에 맞아요."))
        if ctx.pregnancy in ("pregnant", "lactating"):
            preg = rules.pregnancy_cautions(item_id)
            if preg:
                notes.append(Note(kind="caution", level="warn",
                                  text=f"식약처 주의사항: 임신·수유 중 섭취에 주의가 필요한 성분({', '.join(preg)})이 있어요."))
        if not notes:
            notes.append(Note(kind="reason", level="info", text="지금 드시는 영양제와 겹치는 성분이 없어요."))
        return notes

    def cautions_text(self, item_id: str) -> list[str]:
        """MFDS 섭취 시 주의사항 sentences for the item's main ingredient."""
        main = self.rules.main(item_id)
        return list(dict.fromkeys(r["caution"] for r in self.ref.cautions.get(main or "", []) if r["caution"]))[:3]

    # ---------- output ----------
    def item_out(self, it: Item) -> ItemOut:
        ref, main = self.ref, self.b.main_ing.get(it.id)
        main_name = it.one("has_main_ingredient")
        return ItemOut(
            id=it.id, name=it.name, brand=it.one("made_by_brand"),
            main=IngredientOut(id=main, name=ref.ko(main, main_name or "")) if (main or main_name) else None,
            ingredients=[ref.ko(i, i) for i in sorted(self.b.contains_ing.get(it.id, set()))],
            form=it.one("has_form"), category=it.one("in_category"), intended_for=it.many("intended_for"),
            review_count=(st := self.reviews.of(it.id)).count, rating_avg=st.avg,
            image=self.images.get(it.id) if self.images else None,
            **self._price(it.id))

    def _price(self, item_id: str) -> dict:
        if not self.images:
            return {}
        usd, est = self.images.price_usd(item_id)
        return {"price_usd": usd, "price_estimated": est, "price": self.images.krw(usd)}

    def _out(self, rows) -> list[Rec]:
        return [Rec(item=self.item_out(it), score=round(s, 3), notes=n) for it, s, n in rows]
