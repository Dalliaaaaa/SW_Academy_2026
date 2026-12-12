"""Load a SPiKE serving bundle (tools/export_embeddings.py, formatVersion 2) and the KG attributes in it."""

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .reference import Reference


def _rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@dataclass
class Item:
    id: str
    row: int
    name: str
    rel: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))   # relation -> aux names

    def one(self, relation: str) -> str | None:
        v = self.rel.get(relation)
        return v[0] if v else None

    def many(self, relation: str) -> list[str]:
        return self.rel.get(relation, [])


@dataclass
class Bundle:
    folder: Path
    manifest: dict
    items: list[Item]
    by_id: dict[str, Item]
    item_emb: np.ndarray            # [items, dim]
    user_emb: np.ndarray            # [users, dim]
    user_row: dict[str, int]
    purchases: list[list[int]]      # user row -> item rows
    popularity: np.ndarray          # purchases per item row
    complements: set                # frozenset({aux name, aux name})

    item_text: np.ndarray | None = None   # [items, dim'] item profile text vectors, length 1 (TEXT_ITEM_DIR)
    text_manifests: dict = field(default_factory=dict)   # "item" / "user" -> manifest.json of the text folders

    # ingredient ids resolved through the reference tables
    main_ing: dict[str, str | None] = field(default_factory=dict)
    contains_ing: dict[str, set] = field(default_factory=dict)
    restored: dict = field(default_factory=dict)    # restore_missing_ingredients() report


def _read_vectors(path: Path, rows: int, dim: int) -> np.ndarray:
    v = np.fromfile(path, dtype="<f4")
    if v.size != rows * dim:
        raise ValueError(f"{path.name}: {v.size} floats, expected {rows} x {dim}")
    return v.reshape(rows, dim)


def load_bundle(folder: Path, ref: Reference) -> Bundle:
    if not folder.exists():
        raise FileNotFoundError(
            f"bundle folder not found: {folder}. Run `python tools/make_demo_bundle.py` "
            f"or set BUNDLE_DIR to a SPiKE export/ folder.")
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    dim = int(manifest["dim"])

    item_ids = (folder / "item_ids.txt").read_text(encoding="utf-8").split()
    user_ids = (folder / "user_ids.txt").read_text(encoding="utf-8").split()
    names = {r["item_id"]: r["name"] for r in _rows(folder / "items.csv")}
    auxs = {r["aux_id"]: r["name"] for r in _rows(folder / "auxs.csv")}

    items = [Item(i, n, names.get(i, i)) for n, i in enumerate(item_ids)]
    by_id = {it.id: it for it in items}
    complements = set()
    for t in _rows(folder / "kg.csv"):
        if t["head_type"] == "item" and t["head"] in by_id:
            tail = auxs.get(t["tail"], t["tail"]) if t["tail_type"] == "aux" else t["tail"]
            by_id[t["head"]].rel[t["relation"]].append(tail)
        elif t["relation"] == "complements":
            complements.add(frozenset((auxs.get(t["head"], t["head"]), auxs.get(t["tail"], t["tail"]))))

    purchases = [[int(x) for x in line.split()] for line in
                 (folder / "purchases.txt").read_text(encoding="utf-8").splitlines()]
    pop = Counter(r for rows in purchases for r in rows)
    popularity = np.array([pop.get(i, 0) for i in range(len(items))], dtype=np.float32)

    b = Bundle(folder, manifest, items, by_id,
               _read_vectors(folder / "item_emb.f32", len(items), dim),
               _read_vectors(folder / "user_emb.f32", len(user_ids), dim),
               {u: n for n, u in enumerate(user_ids)}, purchases, popularity, complements)
    for it in items:
        b.main_ing[it.id] = ref.ingredient_of(it.one("has_main_ingredient") or "")
        b.contains_ing[it.id] = {x for x in (ref.ingredient_of(n) for n in it.many("contains_ingredient")) if x}
        if b.main_ing[it.id]:
            b.contains_ing[it.id].add(b.main_ing[it.id])
    restore_missing_ingredients(b, ref)
    return b


def _title_pattern(ref: Reference, ing_id: str) -> re.Pattern:
    ing = ref.ingredients[ing_id]
    words = {ing.name_en.lower(), *ing.synonyms}
    if ing_id == "vitamin_d":
        words |= {"d-3", "vitamin d-3", "vit d", "vit d3"}
    if ing_id == "vitamin_c":
        words |= {"vit c", "ester-c"}
    alts = "|".join(sorted((re.escape(w).replace(r"\ ", r"[\s-]?") for w in words if len(w) >= 2), key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9])", re.I)


def restore_missing_ingredients(b: Bundle, ref: Reference) -> None:
    """Ingredients of the reference that the KG never names (supplement_v2 removed the hub nodes Vitamin C,
    Vitamin D, Magnesium, Zinc as 'giant aux': linked to too many items to help the model). The rules still need
    them (rule 4 same main ingredient, rule 5 D3 -> K2, overlap warnings), so they are put back for the rules only,
    never for the model: from the item's DSLD label (reference/item_doses.csv), its category name (in_category
    "Vitamin D"), or its title. The main ingredient is set only when the KG has none: the category's ingredient,
    else the one restored ingredient that the title names first."""
    present = {i for s in b.contains_ing.values() for i in s}
    missing = {i for i in ref.ingredients if i not in present and ref.ingredients[i].kr_status not in
               ("blocked_import", "drug_in_kr")}
    report = {"ingredients": sorted(missing), "contains_added": 0, "main_set": 0}
    if not missing:
        b.restored = report
        return
    pats = {i: _title_pattern(ref, i) for i in missing}
    for it in b.items:
        cats = {ref.ingredient_of(c) for c in it.many("in_category")} & missing
        label = ref.item_doses.get(it.id, set()) & missing
        hits = sorted(((m.start(), i) for i, p in pats.items() if (m := p.search(it.name))), key=lambda x: x[0])
        found = cats | label | {i for _, i in hits}
        new = found - b.contains_ing[it.id]
        if new:
            b.contains_ing[it.id] |= new
            report["contains_added"] += 1
        if not b.main_ing[it.id]:
            main = next(iter(cats), None) if len(cats) == 1 else None
            if not main and hits and not b.contains_ing[it.id] - missing - {"calcium"}:
                main = hits[0][1]           # e.g. "Pure Encapsulations Vitamin D3 Liquid"
            if main:
                b.main_ing[it.id] = main
                report["main_set"] += 1
    b.restored = report


class BundleMismatch(RuntimeError):
    """Folders from different training runs, or files that are not the ones their manifest describes."""


def _sha_ok(path: Path, expected: str | None) -> bool:
    if not expected:
        return True
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest() == expected


def _text_manifest(folder: Path, bundle: Bundle, side: str) -> dict:
    path = folder / "manifest.json"
    if not path.exists():
        raise BundleMismatch(f"{side} 텍스트 벡터 폴더에 manifest.json 이 없습니다: {folder}")
    m = json.loads(path.read_text(encoding="utf-8"))
    want, got = bundle.manifest.get("modelVersion"), m.get("modelVersion")
    if want != got:
        raise BundleMismatch(
            f"modelVersion 이 다릅니다: 번들 {want} ({bundle.folder}) / {side} 텍스트 {got} ({folder}). "
            f"같은 학습에서 내보낸 폴더끼리만 같이 쓸 수 있어요. 그 폴더를 빼려면 TEXT_{side.upper()}_DIR= 로 비우세요.")
    return m


def load_text_items(folder: Path, bundle: Bundle) -> np.ndarray:
    """item_text_emb.f32, rows in the bundle's item order (the export keeps the same order; checked here)."""
    m = _text_manifest(folder, bundle, "item")
    spec = m["items"]
    ids = (folder / spec["ids"]).read_text(encoding="utf-8").split()
    vec_path = folder / spec["vectors"]
    if not _sha_ok(vec_path, m.get("sha256", {}).get(spec["vectors"])):
        raise BundleMismatch(f"{vec_path} 의 sha256 이 manifest 와 다릅니다 (파일이 바뀌었거나 덜 복사됨)")
    v = _read_vectors(vec_path, len(ids), int(m["dim"]))
    row = {i: n for n, i in enumerate(ids)}
    missing = [it.id for it in bundle.items if it.id not in row]
    if missing:
        raise BundleMismatch(f"텍스트 벡터에 없는 상품이 {len(missing)}개 있습니다 (예: {missing[:3]})")
    order = np.array([row[it.id] for it in bundle.items])
    v = v[order]
    if not m.get("normalized"):
        v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
    bundle.text_manifests["item"] = m
    return v


def check_text_user(folder: Path, bundle: Bundle) -> dict:
    """Only the version for now: the user text vectors are of the dataset's users, not of web members."""
    m = _text_manifest(folder, bundle, "user")
    bundle.text_manifests["user"] = m
    return m


def check_bundle_files(bundle: Bundle) -> None:
    """The bundle's own vectors and ids must be the files its manifest names (sha256, when the manifest has them)."""
    for name, expected in bundle.manifest.get("sha256", {}).items():
        path = bundle.folder / name
        if name.endswith((".f32", ".txt")) and path.exists() and not _sha_ok(path, expected):
            raise BundleMismatch(f"{path} 의 sha256 이 manifest 와 다릅니다 (파일이 바뀌었거나 덜 복사됨)")
