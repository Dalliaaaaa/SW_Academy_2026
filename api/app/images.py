"""상품 대표 이미지 주소와 가격 (아마존). KG·번들에는 둘 다 없어서 Amazon Reviews 2023 메타에서 따로 모은다.

AMAZON_DIR/item_meta.csv (item_id, image_url, thumb_url, price_usd) 가 없으면, 서버가 켜질 때 **뒤에서(백그라운드)**
메타 파일(AMAZON_META: 내려받아 둔 파일, 없으면 McAuley Lab 주소에서 바로 스트리밍, Health_and_Household 약 3분)을
읽어 번들 상품의 대표 이미지(MAIN, 없으면 첫 이미지) 주소와 가격(달러)을 모아 저장한다. 그동안 서버는 그대로 돌고,
다 모으면 다시 켜지 않아도 바로 보인다. 예전 버전이 만든 item_images.csv(이미지만)가 있으면 그동안 그것을 쓴다.
이미지는 내려받지 않고 주소만 둔다: 브라우저가 아마존 CDN 에서 바로 불러온다.

가격: 메타의 price (달러, 2023년 수집 당시 값). 없는 상품은 같은 분류(in_category)의 중간 가격, 그것도 없으면 전체
중간 가격을 '예상가'로 쓴다 (estimated). 결제는 원화로: USD_KRW 환율로 바꿔 100원 단위로 반올림한다.

직접 만들려면: python tools/fetch_item_images.py [메타 파일 또는 주소]
"""

import csv
import gzip
import io
import json
import logging
import re
import statistics
import threading
import time
import urllib.request
from pathlib import Path

log = logging.getLogger("uvicorn.error")

FIELDS = ["item_id", "image_url", "thumb_url", "price_usd"]


def pick_image(meta: dict) -> tuple[str | None, str | None]:
    """MAIN 이미지 우선, 없으면 첫 이미지. (large, thumb)."""
    imgs = meta.get("images") or []
    if not imgs:
        return None, None
    main = next((im for im in imgs if (im.get("variant") or "").upper() == "MAIN"), imgs[0])
    large = main.get("large") or main.get("hi_res") or main.get("thumb")
    return large, main.get("thumb") or large


def parse_price(v) -> float | None:
    """메타 price: 19.99, "19.99", "$19.99", "from 12.99", None, "—" ... -> 달러 (없거나 이상하면 None)."""
    if isinstance(v, (int, float)):
        p = float(v)
    else:
        m = re.search(r"\d+(?:[.,]\d{1,2})?", str(v or "").replace(",", ""))
        if not m:
            return None
        p = float(m.group(0))
    return round(p, 2) if 0.5 <= p <= 2000 else None


def _open_meta(src: str):
    if src.startswith(("http://", "https://")):
        raw = urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "supplement-web"}), timeout=60)
        return io.TextIOWrapper(gzip.GzipFile(fileobj=raw), encoding="utf-8")
    path = Path(src).expanduser()
    return io.TextIOWrapper(gzip.open(path), encoding="utf-8") if path.suffix == ".gz" else open(path, encoding="utf-8")


def fetch(src: str, need: set[str], out: Path, progress=log.warning) -> dict[str, tuple]:
    """메타를 한 줄씩 읽어 need 상품의 (이미지, 썸네일, 가격)을 모아 out(csv)에 쓴다."""
    need, found, n, t0 = set(need), {}, 0, time.time()
    progress(f"상품 이미지·가격 모으는 중: {src} (상품 {len(need):,}개)")
    with _open_meta(src) as f:
        for line in f:
            n += 1
            if n % 200_000 == 0:
                progress(f"  메타 {n:,}줄, {time.time() - t0:,.0f}초, 찾음 {len(found):,}")
            try:
                meta = json.loads(line)
            except ValueError:
                continue
            iid = (meta.get("parent_asin") or "").strip()
            if iid in need:
                large, thumb = pick_image(meta)
                found[iid] = (large or "", thumb or large or "", parse_price(meta.get("price")))
                need.discard(iid)
                if not need:
                    break
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".csv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        w.writerows((k, a, b, "" if p is None else p) for k, (a, b, p) in found.items())
    tmp.replace(out)
    priced = sum(1 for v in found.values() if v[2] is not None)
    progress(f"상품 이미지 {sum(1 for v in found.values() if v[0]):,}개, 가격 {priced:,}개 저장 ({out}). "
             f"가격이 없는 상품은 같은 분류의 중간 가격(예상가)으로 보여요")
    return found


class ItemImages:
    """이미지 주소와 가격. bundle 이 있으면 가격이 없는 상품에 분류별 중간 가격을 채운다."""

    def __init__(self, path: Path, bundle=None, usd_krw: float = 1400.0):
        self.path = path                                   # item_meta.csv
        self.legacy = path.with_name("item_images.csv")     # 예전 버전 (이미지만)
        self.bundle, self.usd_krw = bundle, usd_krw
        self.urls: dict[str, tuple[str, str]] = {}
        self.prices: dict[str, float] = {}                 # 메타에 있던 가격 (달러)
        self.estimated: dict[str, float] = {}              # 분류별 중간 가격으로 채운 것
        self.status = "none"                               # none / loaded / fetching / failed
        self.error = ""
        self._thread: threading.Thread | None = None
        if path.exists():
            self._load(path)
        elif self.legacy.exists():
            self._load(self.legacy)
            self.status = "images_only"

    def _load(self, path: Path) -> None:
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self._set({r["item_id"]: (r.get("image_url") or "", r.get("thumb_url") or r.get("image_url") or "",
                                  parse_price(r.get("price_usd")) if r.get("price_usd") else None) for r in rows})
        self.status = "loaded"

    def _set(self, found: dict[str, tuple]) -> None:
        self.urls = {k: (a, b) for k, (a, b, _p) in found.items() if a}
        self.prices = {k: p for k, (_a, _b, p) in found.items() if p is not None}
        self._estimate()

    def _estimate(self) -> None:
        """가격이 없는 상품: 같은 분류(in_category)의 중간 가격, 그것도 없으면 전체 중간 가격."""
        self.estimated = {}
        if not self.bundle or not self.prices:
            return
        by_cat: dict[str, list[float]] = {}
        for it in self.bundle.items:
            p = self.prices.get(it.id)
            if p is not None:
                for c in it.many("in_category") or ["_"]:
                    by_cat.setdefault(c, []).append(p)
        med = {c: round(statistics.median(v), 2) for c, v in by_cat.items() if len(v) >= 3}
        overall = round(statistics.median(self.prices.values()), 2)
        for it in self.bundle.items:
            if it.id not in self.prices:
                cats = [med[c] for c in it.many("in_category") if c in med]
                self.estimated[it.id] = cats[0] if cats else overall

    # ---------- 읽기 ----------
    def get(self, item_id: str) -> str | None:
        v = self.urls.get(item_id)
        return v[0] if v else None

    def price_usd(self, item_id: str) -> tuple[float | None, bool]:
        """(달러, 예상가인지)."""
        if item_id in self.prices:
            return self.prices[item_id], False
        if item_id in self.estimated:
            return self.estimated[item_id], True
        return None, False

    def krw(self, usd: float | None) -> int | None:
        """결제 금액 (원): 환율로 바꿔 100원 단위로 반올림."""
        return int(round(usd * self.usd_krw / 100.0)) * 100 if usd is not None else None

    # ---------- 모으기 ----------
    def fetch_in_background(self, src: str, item_ids: list[str]) -> None:
        """item_meta.csv 가 없을 때만. 서버는 기다리지 않는다."""
        if self.path.exists() or self._thread:
            return

        def run():
            prev = self.status
            self.status = "fetching"
            try:
                self._set(fetch(src, set(item_ids), self.path))
                self.status = "loaded"
            except Exception as e:                        # 네트워크·파일 문제: 그대로 두고 다음에 다시
                self.status, self.error = ("images_only" if prev == "images_only" else "failed"), str(e)
                log.error("상품 이미지·가격을 모으지 못했습니다: %s (서버를 다시 켜면 다시 시도)", e)

        self._thread = threading.Thread(target=run, name="item-meta", daemon=True)
        self._thread.start()

    def summary(self) -> str:
        return {"loaded": f"{len(self.urls):,} images, {len(self.prices):,} prices (+{len(self.estimated):,} estimated)",
                "images_only": f"{len(self.urls):,} images, no prices yet",
                "fetching": "fetching…", "failed": f"failed: {self.error}"}.get(self.status, "none")
