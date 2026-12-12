"""상품 대표 이미지 주소·가격 모으기 (서버가 켜질 때 알아서 하므로 보통은 필요 없다). 자세한 것은 app/images.py.

    python tools/fetch_item_images.py                                   # AMAZON_META (기본: McAuley Lab 주소)
    python tools/fetch_item_images.py ~/Downloads/meta_Health_and_Household.jsonl.gz
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from app import config
    from app.images import fetch
    src = sys.argv[1] if len(sys.argv) > 1 else (config.AMAZON_META or config.AMAZON_META_URL)
    items = (config.BUNDLE_DIR / "item_ids.txt").read_text(encoding="utf-8").split()
    fetch(src, set(items), config.AMAZON_DIR / "item_meta.csv", progress=print)
    return 0


if __name__ == "__main__":
    sys.exit(main())
