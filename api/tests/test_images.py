"""상품 이미지·가격 모으기 (app/images.py) — 메타 파일 흉내로."""

import gzip
import json
import time

from app.engine import bundle
from app.images import ItemImages, fetch, parse_price, pick_image


def test_pick_image_prefers_main():
    meta = {"images": [{"variant": "PT01", "large": "a.jpg"}, {"variant": "MAIN", "large": "m.jpg", "thumb": "t.jpg"}]}
    assert pick_image(meta) == ("m.jpg", "t.jpg")
    assert pick_image({"images": []}) == (None, None)


def test_parse_price():
    assert parse_price(19.99) == 19.99 and parse_price("$12.50") == 12.5 and parse_price("from 1,299.00") == 1299.0
    assert parse_price(None) is None and parse_price("—") is None and parse_price(0) is None


def _meta(tmp_path, rows):
    path = tmp_path / "meta.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
    return str(path)


def test_fetch_writes_csv_and_loads_in_background(tmp_path):
    src = _meta(tmp_path, [
        {"parent_asin": "A1", "images": [{"variant": "MAIN", "large": "https://m.media-amazon.com/a1.jpg"}], "price": 10.0},
        {"parent_asin": "B2", "images": [], "price": None},
        {"parent_asin": "ZZ", "images": [{"variant": "MAIN", "large": "z.jpg"}]}])
    out = tmp_path / "item_meta.csv"
    found = fetch(src, {"A1", "B2"}, out, progress=lambda *_: None)
    assert found["A1"][0] == "https://m.media-amazon.com/a1.jpg" and found["A1"][2] == 10.0 and found["B2"][2] is None

    out.unlink()
    imgs = ItemImages(out)
    assert imgs.get("A1") is None
    imgs.fetch_in_background(src, ["A1", "B2"])
    for _ in range(50):
        if imgs.status == "loaded":
            break
        time.sleep(0.05)
    assert imgs.get("A1") == "https://m.media-amazon.com/a1.jpg" and imgs.price_usd("A1") == (10.0, False)
    assert imgs.krw(10.0) == 14000 and imgs.krw(12.34) == 17300


def test_missing_prices_take_the_category_median(tmp_path):
    items = bundle.items
    cat = next(c for it in items for c in it.many("in_category"))
    same = [it for it in items if cat in it.many("in_category")]
    rows = [{"parent_asin": it.id, "images": [], "price": 10.0 + n} for n, it in enumerate(same[:3])]
    out = tmp_path / "item_meta.csv"
    fetch(_meta(tmp_path, rows), {it.id for it in items}, out, progress=lambda *_: None)
    imgs = ItemImages(out, bundle)
    if len(same) > 3:
        assert imgs.price_usd(same[3].id) == (11.0, True)
    other = next(it for it in items if it.id not in {s.id for s in same[:3]})
    assert imgs.price_usd(other.id)[1] is True
