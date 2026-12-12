"""Post-processing rules from 「추천_후처리_요구사항_요청서_supplement.xlsx」 (rules 1-12, 기타 1-3, 1-6, 1-8).

The model ranks; these rules turn its ranking into a "complement" list: drop what the person already takes,
lift what goes with it, keep the list safe for Korea and varied.
"""

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from . import config
from .bundle import Bundle, Item
from .reference import Reference
from .schemas import Note, Profile


def josa(word: str, after_consonant: str, after_vowel: str) -> str:
    """Attach a Korean particle by the word's last sound: josa('칼슘', '과', '와') -> '칼슘과'."""
    if not word:
        return word
    c = word.rstrip("’'\")\" ")[-1:] or word[-1]
    if "가" <= c <= "힣":
        return word + (after_consonant if (ord(c) - 0xAC00) % 28 else after_vowel)
    return word + (after_consonant if c.upper() in "LMNR136780" else after_vowel)


def with_(word: str) -> str:
    return josa(word, "과", "와")


@dataclass
class Context:
    owned: list[str] = field(default_factory=list)      # bought + 영양제함 + cart (rule ① "사용자가 산 상품")
    owned_ingredients: set = field(default_factory=set)  # 성분만 입력한 것
    viewing: str | None = None                          # rule ③ "지금 보고 있는 상품"
    goals: list[str] = field(default_factory=list)
    allergens: set = field(default_factory=set)
    pregnancy: str = "none"


def context_from(profile: Profile, bundle: Bundle, extra_owned=(), viewing=None, goals=()) -> Context:
    owned = list(dict.fromkeys([*profile.taking, *extra_owned]))
    if profile.user_id in bundle.user_row:
        owned += [bundle.items[r].id for r in bundle.purchases[bundle.user_row[profile.user_id]]]
    health = profile.health_consent
    return Context(
        owned=[i for i in dict.fromkeys(owned) if i in bundle.by_id],
        owned_ingredients=set(profile.taking_ingredients),
        viewing=viewing,
        goals=list(goals),
        allergens=set(profile.allergens) if health else set(),
        pregnancy=profile.pregnancy if health else "none",
    )


class Rules:
    def __init__(self, bundle: Bundle, ref: Reference):
        self.b, self.ref = bundle, ref
        self.blocked, self.drugs = ref.blocked(), ref.drugs()
        pairs = set()
        for pair in bundle.complements:                     # kg.csv complements (aux -> aux)
            ings = [ref.ingredient_of(n) for n in pair]
            if all(ings):
                pairs.add(frozenset(ings))
        self.pairs = pairs or ref.routine_pairs             # fall back to routines.csv, the source of complements

    # ---------- attribute helpers ----------
    def main(self, item_id: str) -> str | None:
        return self.b.main_ing.get(item_id)

    def complements_of(self, ingredients: set) -> dict[str, str]:
        """ingredient -> the owned ingredient it goes with (both directions, rule 5)."""
        out = {}
        for pair in self.pairs:
            a, *rest = tuple(pair)
            b = rest[0] if rest else a
            if a in ingredients and b not in ingredients:
                out.setdefault(b, a)
            if b in ingredients and a not in ingredients:
                out.setdefault(a, b)
        return out

    def allergens_of(self, item: Item) -> set:
        found = set(self.ref.item_allergens.get(item.id, set()))
        if item.id in self.ref.item_allergens:              # a DSLD label was found: trust it
            return found
        ings = self.b.contains_ing.get(item.id, set())
        title = item.name.lower()
        for allergen, ing_set in self.ref.allergen_ingredients.items():
            if ings & ing_set:
                found.add(allergen)
        for allergen, rows in self.ref.allergen_keywords.items():
            for ing, words in rows:
                if (ing is None or ing in ings) and any(w in title for w in words):
                    found.add(allergen)
        if "gluten" in found and "gluten-free" in title:
            found.discard("gluten")
        return found

    def pregnancy_cautions(self, item_id: str) -> list[str]:
        out = []
        for ing in self.b.contains_ing.get(item_id, set()):
            for row in self.ref.cautions.get(ing, []):
                if row.get("pregnancy") == "1" or row.get("lactation") == "1":
                    out.append(self.ref.ko(ing, ing))
                    break
        return out

    # ---------- the pipeline ----------
    def apply(self, scores: np.ndarray, ctx: Context, limit: int = config.LIST_LENGTH,
              owned_excluded: bool = True) -> list[tuple[Item, float, list[Note]]]:
        b, ref = self.b, self.ref
        owned_items = [b.by_id[i] for i in ctx.owned]
        owned_rows = {it.row for it in owned_items}
        owned_mains = {self.main(it.id) for it in owned_items} - {None} | ctx.owned_ingredients
        owned_contains = set().union(*(b.contains_ing.get(it.id, set()) for it in owned_items)) | ctx.owned_ingredients
        owned_families = {f for it in owned_items for f in it.many("in_product_family")}
        owned_brands = {x for it in owned_items for x in it.many("made_by_brand")}
        owned_targets = {x for it in owned_items for x in it.many("intended_for")}
        goes_with = self.complements_of(owned_mains)

        view = b.by_id.get(ctx.viewing or "")
        view_main = self.main(view.id) if view else None
        view_families = set(view.many("in_product_family")) if view else set()
        view_goes_with = self.complements_of({view_main}) if view_main else {}

        goal_ings = set().union(*(ref.goal_ingredients.get(g, set()) for g in ctx.goals)) if ctx.goals else None

        n_cand = min(len(b.items), max(limit * config.CANDIDATE_FACTOR, 50))
        order = np.argsort(-scores)[: n_cand * 3]
        cand_scores = scores[order]
        std = float(cand_scores.std()) or 1.0

        out = []
        for row, s in zip(order, cand_scores):
            it = b.items[int(row)]
            if owned_excluded and it.row in owned_rows:
                continue
            if view and it.id == view.id:
                continue
            ings = b.contains_ing.get(it.id, set())
            main = self.main(it.id)
            if ings & self.blocked or ings & self.drugs:                          # rules 1, 2
                continue
            if owned_families & set(it.many("in_product_family")):                # rule 3
                continue
            if main and main in owned_mains:                                       # rule 4
                continue
            if view_families & set(it.many("in_product_family")):                 # rule 10
                continue
            if view_main and main == view_main:                                    # rule 11
                continue
            if goal_ings is not None and main not in goal_ings:                   # 기타 1-3
                continue
            targets = set(it.many("intended_for"))
            restricted = targets & config.RESTRICTED_TARGETS
            if restricted and not (restricted & owned_targets) and not (
                    ctx.pregnancy in ("pregnant", "planning", "lactating") and targets & config.PREGNANCY_TARGETS):
                continue                                                           # 기타 1-1

            score = float(s) / std
            notes: list[Note] = []
            if main and main in view_goes_with:                                    # rule 12
                score += config.BOOST["very_strong"]
                notes.append(Note(kind="reason", level="good",
                                  text=f"{with_(ref.ko(view_goes_with[main]))} 함께"))
            if main and main in goes_with:                                         # rule 5
                score += config.BOOST["strong"]
                notes.append(Note(kind="reason", level="good",
                                  text=f"{with_(ref.ko(goes_with[main]))} 함께 먹으면 좋아요"))
            if goal_ings is not None or ctx.goals:
                names = [ref.goals.get(g, g) for g in ctx.goals if main in ref.goal_ingredients.get(g, set())]
                if names:
                    notes.append(Note(kind="reason", level="good", text=f"목표 · {names[0]}"))
            if owned_brands & set(it.many("made_by_brand")):                       # rule 6
                score += config.BOOST["weak"]
                notes.append(Note(kind="reason", text="자주 사시는 브랜드"))
            if owned_targets & targets:                                            # rule 7
                score += config.BOOST["weak"]

            hit = self.allergens_of(it) & ctx.allergens                            # 기타 1-6
            if hit:
                score += config.PENALTY["strong"]
                notes.append(Note(kind="caution", level="warn",
                                  text=f"알레르기 확인: {', '.join(ref.allergen_names.get(a, a) for a in sorted(hit))}"))
            if ctx.pregnancy in ("pregnant", "lactating"):
                preg = self.pregnancy_cautions(it.id)
                if preg:
                    score += config.PENALTY["weak"]
                    notes.append(Note(kind="caution", level="warn",
                                      text=f"임신·수유 중 섭취 주의 성분: {', '.join(preg)}"))
            overlap = ings & owned_contains
            if overlap:
                notes.append(Note(kind="caution", level="warn",
                                  text=f"이미 드시는 성분 포함: {', '.join(ref.ko(i, i) for i in sorted(overlap))}"))
            out.append((it, score, notes))

        out.sort(key=lambda x: -x[1])
        mains, brands, final = Counter(), Counter(), []
        for it, score, notes in out:                                               # rules 8, 9
            m, br = self.main(it.id), it.one("made_by_brand")
            if m and mains[m] >= config.CAP_SAME_MAIN:
                continue
            if br and brands[br] >= config.CAP_SAME_BRAND:
                continue
            mains[m] += 1 if m else 0
            brands[br] += 1 if br else 0
            final.append((it, score, notes))
            if len(final) >= limit:
                break
        return final
