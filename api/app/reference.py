"""The KG team's reference tables (submission_supplement_v2/reference) used by the post-processing rules."""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


@dataclass
class Ingredient:
    id: str
    name_en: str
    name_ko: str
    kr_status: str            # blocked_import / drug_in_kr / hfood_notified / ...
    category: str
    synonyms: list[str]
    function_ko: str


@dataclass
class Reference:
    ingredients: dict[str, Ingredient] = field(default_factory=dict)
    goals: dict[str, str] = field(default_factory=dict)                 # goal_id -> 한국어 이름
    goal_ingredients: dict[str, set] = field(default_factory=lambda: defaultdict(set))
    routine_pairs: set = field(default_factory=set)                     # frozenset({ing, ing})
    allergen_names: dict[str, str] = field(default_factory=dict)        # allergen_id -> 한국어 이름
    allergen_ingredients: dict[str, set] = field(default_factory=lambda: defaultdict(set))
    allergen_keywords: dict[str, list] = field(default_factory=lambda: defaultdict(list))
    item_allergens: dict[str, set] = field(default_factory=dict)        # item_id -> allergen ids (DSLD label)
    item_doses: dict[str, set] = field(default_factory=dict)            # item_id -> ingredient ids (DSLD label)
    cautions: dict[str, list] = field(default_factory=lambda: defaultdict(list))  # ingredient -> MFDS rows
    _lookup: dict[str, str] = field(default_factory=dict)               # normalised name -> ingredient id

    def ingredient_of(self, name: str) -> str | None:
        """Map a KG aux name (e.g. "Vitamin D", "Yohimbe (Yohimbine)") to an ingredient id."""
        if not name:
            return None
        key = _norm(name)
        if key in self._lookup:
            return self._lookup[key]
        base = _norm(re.sub(r"\(.*?\)", "", name))
        return self._lookup.get(base)

    def ko(self, ingredient_id: str | None, fallback: str = "") -> str:
        ing = self.ingredients.get(ingredient_id or "")
        return ing.name_ko if ing and ing.name_ko else fallback

    def blocked(self) -> set:
        return {i for i, x in self.ingredients.items() if x.kr_status == "blocked_import"}

    def drugs(self) -> set:
        return {i for i, x in self.ingredients.items() if x.kr_status == "drug_in_kr"}


ALLERGEN_KO_EXTRA = {"egg": "달걀", "sesame": "참깨", "peanut": "땅콩", "wheat": "밀"}


def load_reference(folder: Path) -> Reference:
    ref = Reference()
    for r in _rows(folder / "ingredients.csv"):
        ing = Ingredient(r["ingredient_id"], r["name_en"], r.get("name_ko") or "", r.get("kr_status") or "",
                         r.get("category") or "", [s for s in (r.get("synonyms") or "").split("|") if s],
                         r.get("mfds_function_ko") or "")
        ref.ingredients[ing.id] = ing
        for name in (ing.id.replace("_", " "), ing.name_en, re.sub(r"\(.*?\)", "", ing.name_en), *ing.synonyms):
            ref._lookup.setdefault(_norm(name), ing.id)

    for r in _rows(folder / "health_goals.csv"):
        ref.goals[r["goal_id"]] = r["name_ko"]
    for r in _rows(folder / "goal_map.csv"):
        if r["source_type"] == "ingredient":
            ref.goal_ingredients[r["goal_id"]].add(r["source"])

    for r in _rows(folder / "routines.csv"):
        ings = [i for i in r["ingredients"].split("|") if i]
        for a, b in combinations(ings, 2):
            ref.routine_pairs.add(frozenset((a, b)))

    for r in _rows(folder / "allergens.csv"):
        ref.allergen_names[r["allergen_id"]] = r["name_ko"]
        if r["ingredient_id"]:
            if r["title_keywords"]:      # e.g. krill only for omega_3: keywords decide, not the ingredient
                ref.allergen_keywords[r["allergen_id"]].append((r["ingredient_id"], r["title_keywords"].split("|")))
            else:
                ref.allergen_ingredients[r["allergen_id"]].add(r["ingredient_id"])
        elif r["title_keywords"]:
            ref.allergen_keywords[r["allergen_id"]].append((None, r["title_keywords"].split("|")))
    for k, v in ALLERGEN_KO_EXTRA.items():
        ref.allergen_names.setdefault(k, v)

    for r in _rows(folder / "item_allergens.csv"):
        ref.item_allergens[r["item_id"]] = {a for a in r["allergens"].split("|") if a}

    for r in _rows(folder / "item_doses.csv"):
        if r.get("ingredient_id"):
            ref.item_doses.setdefault(r["item_id"], set()).add(r["ingredient_id"])

    for r in _rows(folder / "mfds_cautions.csv"):
        if r["ingredient_id"]:
            ref.cautions[r["ingredient_id"]].append(r)
    return ref
