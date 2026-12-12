"""서비스 DB 주문·리뷰 → SPiKE interactions.jsonl 형식 (재학습 때 알고리즘 파트에 넘기는 파일).

    python tools/export_interactions.py --out service_interactions.jsonl [--base <기존 interactions.jsonl>]

- 회원 ID 앞에 "svc_" 를 붙여 학습 데이터(아마존) 사용자와 섞이지 않게 한다
- 취소된 주문은 빼고, 같은 (회원, 상품)은 한 줄. 리뷰가 있으면 review 에 넣는다
- --base 를 주면 그 파일의 키(timestamp, rating 이 있는지)를 따른다. 데이터 명세상 선택 키는 모든 행에 있거나 모두 없어야 한다
- 이 파일을 기존 interactions.jsonl 뒤에 붙이는 일과 재학습은 mySPiKE 쪽에서 한다 (이 프로젝트는 SPiKE 데이터를 고치지 않는다)
"""

import argparse
import json
import sys
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Order, OrderItem, Review  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--base", type=Path, help="기존 interactions.jsonl (키 모양을 맞춘다)")
    p.add_argument("--prefix", default="svc_")
    a = p.parse_args()
    keys = ["user_id", "item_id", "review"]
    if a.base:
        with open(a.base, encoding="utf-8") as f:
            keys = list(json.loads(next(line for line in f if line.strip())))
    init_db()
    with SessionLocal() as db:
        reviews = {(r.user_id, r.item_id): r for r in db.scalars(select(Review))}
        rows = db.execute(select(Order.user_id, OrderItem.item_id, Order.created_at)
                          .join(OrderItem, OrderItem.order_id == Order.id)
                          .where(Order.status.not_in(("cancelled", "pending", "refunded"))).order_by(Order.created_at))
        seen, out = set(), []
        for user_id, item_id, created in rows:
            if (user_id, item_id) in seen:
                continue
            seen.add((user_id, item_id))
            rv = reviews.get((user_id, item_id))
            row = {"user_id": a.prefix + user_id, "item_id": item_id, "review": rv.text if rv else "",
                   "timestamp": int((created if created.tzinfo else created.replace(tzinfo=timezone.utc)).timestamp()), "rating": float(rv.rating) if rv else None}
            out.append({k: row.get(k) for k in keys})
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in out)
    print(f"{a.out}: {len(out)}줄")


if __name__ == "__main__":
    main()
