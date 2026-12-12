"""데이터셋(아마존) 사용자 3명을 회원으로 만든다: 로그인, 주문 내역, 리뷰, 영양제함, 관심.

AMAZON_DIR/demo_users.json (tools/build_amazon_data.py 가 학습 데이터 사용자 중 무작위로 고른 3명) 을 읽어,
서버가 켜질 때 아직 없는 사람만 만든다. 다시 만들려면: python -m app.seed --reset

데이터셋의 한 사람이 남긴 리뷰(= 구매 기록) 중 번들에 있는 상품으로:
  주문 내역  같은 날(UTC) 산 상품을 주문 하나로. 모두 배송완료, 주문 시각 = 리뷰 시각
  리뷰       별점·제목·본문 그대로, 같은 상품을 여러 번 리뷰했으면 전부 그 회원의 리뷰로 (웹에서 고치거나 지울 수 있다)
  영양제함   마지막 구매일에서 CABINET_DAYS 일 안에 산 상품 (최근 것부터 CABINET_MAX 개) = 지금 먹는 영양제
  관심       그보다 전에 사서 별점 4 이상 준 상품 (최근 것부터 WISHLIST_MAX 개) = 다시 살 만한 상품.
             데이터셋에는 '관심' 기록이 없어서 이렇게 정했다
  model_user_id = 데이터셋 user_id → 홈 추천은 학습된 사용자 벡터로 (source: model)
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .engine import bundle, reviews
from .models import AuthIdentity, CabinetItem, Order, OrderItem, Review, User, WishlistItem, utcnow
from .amazon_build import WEAK_PASSWORDS, new_password
from .security import hash_password, verify_password

CABINET_DAYS = 180
CABINET_MAX = 8
WISHLIST_MAX = 6
DELIVERY_DAYS = 3


def _t(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def _review_text(title: str, text: str) -> str:
    title, text = (title or "").strip(), (text or "").strip()
    if title and title.lower() not in text.lower()[:len(title) + 5]:
        return f"{title}\n\n{text}" if text else title
    return text or title or "(내용 없음)"


REVIEWS_VERSION = 2     # 1: 상품마다 마지막 리뷰 하나, 2: 리뷰 전부. demo_users.json 에 적어 한 번만 맞춘다


def add_reviews(db: Session, user: User, rows, have: set | None = None) -> int:
    """데이터셋 리뷰를 그 회원의 리뷰로. have = 이미 있는 (item_id, 작성 시각) 은 건너뛴다. 넣은 수."""
    n = 0
    for r in rows:
        at = _t(r.ts)
        if have is not None and (r.item_id, at.replace(tzinfo=None)) in have:
            continue
        db.add(Review(user_id=user.id, item_id=r.item_id, rating=max(1, min(5, r.rating)),
                      text=_review_text(r.title, r.text), created_at=at, updated_at=at))
        n += 1
    return n


def upgrade_reviews(db: Session) -> bool:
    """예전에 만든 데이터셋 계정(상품마다 리뷰 하나)에 빠진 리뷰를 더한다. 계정마다 한 번만
    (demo_users.json 의 reviews_version), 그래서 웹에서 지운 리뷰가 다시 생기지 않는다."""
    changed = False
    for spec in reviews.demo_users:
        if spec.get("reviews_version", 1) >= REVIEWS_VERSION:
            continue
        ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                     AuthIdentity.provider_user_id == spec["email"].lower()))
        if ident:
            have = {(i, (t.replace(tzinfo=None) if t else t)) for i, t in
                    db.execute(select(Review.item_id, Review.created_at).where(Review.user_id == ident.user_id))}
            rows = [r for r in reviews.by_user(spec["model_user_id"]) if r.item_id in bundle.by_id]
            add_reviews(db, ident.user, rows, have)
        spec["reviews_version"] = REVIEWS_VERSION
        changed = True
    return changed


def _save_demo_users() -> None:
    if reviews.folder:
        (reviews.folder / "demo_users.json").write_text(
            json.dumps(reviews.demo_users, ensure_ascii=False, indent=2), encoding="utf-8")


def seed_user(db: Session, spec: dict) -> User | None:
    """한 사람을 만든다. 이미 있으면 그대로 두고 None."""
    email = spec["email"].lower()
    if db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email", AuthIdentity.provider_user_id == email)):
        return None
    rows = [r for r in reviews.by_user(spec["model_user_id"]) if r.item_id in bundle.by_id]
    first = _t(rows[0].ts) if rows else utcnow()
    user = User(name=spec["nickname"], nickname=spec["nickname"], nickname_key=spec["nickname"].lower(),
                email=email, terms_agreed_at=first, model_user_id=spec["model_user_id"], created_at=first)
    db.add(user)
    db.flush()
    db.add(AuthIdentity(user_id=user.id, provider="email", provider_user_id=email,
                        password_hash=hash_password(spec["password"])))

    # 주문: 같은 날 산 것끼리
    by_day: dict[str, list] = defaultdict(list)
    for r in rows:
        by_day[_t(r.ts).date().isoformat()].append(r)
    for day_rows in by_day.values():
        at = _t(min(r.ts for r in day_rows))
        order = Order(user_id=user.id, status="delivered", recipient=spec["nickname"], created_at=at,
                      shipped_at=at + timedelta(days=1), delivered_at=at + timedelta(days=DELIVERY_DAYS),
                      memo="아마존 구매 기록(데이터셋)에서 가져온 주문")
        order.items = [OrderItem(item_id=i, qty=1) for i in dict.fromkeys(r.item_id for r in day_rows)]
        db.add(order)

    # 리뷰: 데이터셋의 리뷰 전부 (같은 상품을 여러 번 리뷰했으면 여러 개)
    add_reviews(db, user, rows)
    last = {r.item_id: r for r in rows}

    # 영양제함·관심
    if rows:
        end = rows[-1].ts
        recent, older = [], []
        for r in reversed(list(last.values())):              # newest first
            (recent if end - r.ts <= CABINET_DAYS * 86_400_000 else older).append(r)
        for r in sorted(recent, key=lambda r: -r.ts)[:CABINET_MAX]:
            db.add(CabinetItem(user_id=user.id, item_id=r.item_id, started_at=_t(r.ts), source="order",
                               added_at=_t(r.ts)))
        liked = [r for r in sorted(older, key=lambda r: -r.ts) if r.rating >= 4][:WISHLIST_MAX]
        for r in liked:
            db.add(WishlistItem(user_id=user.id, item_id=r.item_id, added_at=_t(r.ts)))
    return user


def upgrade_weak_passwords() -> bool:
    """예전 demo_users.json 의 쉬운 비밀번호(amazon1234)는 브라우저가 '유출된 비밀번호' 경고를 띄운다.
    계정마다 무작위 비밀번호로 바꿔 파일에 다시 쓴다. 바꿨으면 True."""
    changed = False
    for spec in reviews.demo_users:
        if spec.get("password") in WEAK_PASSWORDS or not spec.get("password"):
            spec["password"] = new_password()
            changed = True
    if changed:
        _save_demo_users()
    return changed


def sync_passwords(db: Session) -> None:
    """이미 만든 데이터셋 계정의 비밀번호를 demo_users.json 과 맞춘다."""
    for spec in reviews.demo_users:
        ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                     AuthIdentity.provider_user_id == spec["email"].lower()))
        if ident and not verify_password(spec["password"], ident.password_hash):
            ident.password_hash = hash_password(spec["password"])


def seed_all(reset: bool = False) -> list[str]:
    """demo_users.json 의 사람들을 만든다. 만든 사람의 이메일 목록."""
    made = []
    if not reviews.demo_users:
        return made
    upgrade_weak_passwords()
    with SessionLocal() as db:
        sync_passwords(db)
        fixed = upgrade_reviews(db)
        for spec in reviews.demo_users:
            if reset:
                ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                             AuthIdentity.provider_user_id == spec["email"].lower()))
                if ident:
                    db.delete(ident.user)
                    db.flush()
            if seed_user(db, spec):
                made.append(spec["email"])
            spec["reviews_version"] = REVIEWS_VERSION
        db.commit()
    if fixed or made:
        _save_demo_users()
    return made


def demo_accounts() -> list[dict]:
    """로그인 화면에 보일 계정 (비밀번호 포함: 개발용 DEV_LOGIN 일 때만 화면에 보낸다).
    화면은 고른 계정으로 /auth/demo/{n} 을 불러 로그인한다 (비밀번호를 폼으로 내지 않아 브라우저 경고·저장 창이 안 뜸)."""
    out = []
    for n, spec in enumerate(reviews.demo_users, 1):
        out.append({"n": n, "nickname": spec["nickname"], "email": spec["email"], "password": spec["password"],
                    "model_user_id": spec["model_user_id"], "reviews": reviews.count_by_user(spec["model_user_id"])})
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="데이터셋 사용자 3명을 회원으로 만든다")
    p.add_argument("--reset", action="store_true", help="이미 있으면 지우고 다시 만든다 (웹에서 바꾼 것도 사라짐)")
    a = p.parse_args()
    from .db import init_db
    init_db()
    print("만든 계정:", seed_all(reset=a.reset) or "없음 (이미 있음 또는 demo_users.json 없음)")
