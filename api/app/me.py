"""로그인한 회원의 정보·영양제함·관심·장바구니·주문 (/me)."""

import re
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .auth import DEV_LOGIN, current_user
from .db import get_db
from .engine import bundle, rec, ref
from .models import (Address, CabinetIngredient, CabinetItem, CartItem, HealthProfile, Order, OrderItem, Review,
                     User, UserGoal, WishlistItem, utcnow)
from .schemas import ItemOut, Profile

router = APIRouter(prefix="/me", tags=["me"])

ALLERGENS = {"shellfish", "fish", "bee", "soy", "milk", "tree_nut", "gluten", "egg", "sesame", "peanut", "wheat"}


def known_item(item_id: str):
    it = bundle.by_id.get(item_id)
    if not it:
        raise HTTPException(404, f"모르는 상품입니다: {item_id}")
    return it


def item_out(item_id: str) -> ItemOut | None:
    it = bundle.by_id.get(item_id)
    return rec.item_out(it) if it else None     # 번들이 바뀌어 사라진 상품은 None


def profile_for(user: User) -> Profile:
    """추천 서버가 쓰는 프로필. 건강 정보는 동의(health_profiles 행)가 있을 때만."""
    h = user.health
    return Profile(
        user_id=user.model_user_id, name=user.name, sex=user.sex,
        birth=user.birth_date.isoformat() if user.birth_date else None,
        allergens=h.allergens if h else [], pregnancy=h.pregnancy if h else "none",
        vegan=bool(h and h.vegan), on_medication=bool(h and h.on_medication),
        taking=[c.item_id for c in user.cabinet if c.item_id in bundle.by_id],
        taking_ingredients=[c.ingredient_id for c in user.cabinet_ingredients],
        goals=[g.goal_id for g in user.goals], health_consent=h is not None)


# ---------- 회원 정보 ----------
class HealthOut(BaseModel):
    consent_at: datetime
    allergens: list[str]
    pregnancy: str
    vegan: bool
    on_medication: bool


NICK_RE = r"^[가-힣A-Za-z0-9_]{2,12}$"


def nickname_problem(db: Session, nick: str, me: User | None = None) -> str | None:
    """닉네임을 쓸 수 없으면 이유, 쓸 수 있으면 None. 대소문자는 같은 것으로 본다."""
    if not re.fullmatch(NICK_RE, nick or ""):
        return "2~12자의 한글·영문·숫자·밑줄(_)만 쓸 수 있어요"
    taken = db.scalar(select(User.id).where(User.nickname_key == nick.lower()))
    if taken and (not me or taken != me.id):
        return "이미 쓰고 있는 닉네임이에요"
    return None


def set_nickname(db: Session, user: User, nick: str) -> None:
    problem = nickname_problem(db, nick, user)
    if problem:
        raise HTTPException(409 if "이미" in problem else 422, problem)
    user.nickname, user.nickname_key = nick, nick.lower()


class MeOut(BaseModel):
    id: str
    name: str | None
    nickname: str | None
    email: str | None
    sex: str | None
    birth_date: date | None
    providers: list[str]
    health: HealthOut | None
    goals: list[str]
    model_user_id: str | None


def me_out(user: User) -> MeOut:
    h = user.health
    return MeOut(id=user.id, name=user.name, nickname=user.nickname, email=user.email, sex=user.sex, birth_date=user.birth_date,
                 providers=[i.provider for i in user.identities],
                 health=HealthOut(consent_at=h.consent_at, allergens=h.allergens, pregnancy=h.pregnancy,
                                  vegan=h.vegan, on_medication=h.on_medication) if h else None,
                 goals=[g.goal_id for g in user.goals], model_user_id=user.model_user_id)


@router.get("", response_model=MeOut)
def get_me(user: User = Depends(current_user)):
    return me_out(user)


class BasicIn(BaseModel):
    name: str | None = Field(default=None, max_length=50)
    nickname: str | None = Field(default=None, max_length=20)
    email: EmailStr | None = None
    sex: Literal["female", "male"] | None = None
    birth_date: date | None = None


@router.patch("", response_model=MeOut)
def update_me(body: BasicIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "nickname":
            if v:
                set_nickname(db, user, v.strip())
            continue
        setattr(user, k, v.lower() if k == "email" and v else v)
    db.commit()
    return me_out(user)


class HealthIn(BaseModel):
    consent: bool
    allergens: list[str] = []
    pregnancy: Literal["none", "planning", "pregnant", "lactating"] = "none"
    vegan: bool = False
    on_medication: bool = False


def apply_health(db: Session, user: User, body: HealthIn) -> None:
    """동의하면 저장, 동의하지 않거나 철회하면 건강 정보 행을 지운다. (commit 은 부르는 쪽에서)"""
    if not body.consent:
        if user.health:
            db.delete(user.health)
        return
    bad = set(body.allergens) - ALLERGENS
    if bad:
        raise HTTPException(422, f"모르는 알레르기 값: {sorted(bad)}")
    h = user.health or HealthProfile(user_id=user.id, consent_at=utcnow())
    h.allergens, h.pregnancy, h.vegan, h.on_medication = sorted(set(body.allergens)), body.pregnancy, body.vegan, body.on_medication
    if not user.health:
        db.add(h)


@router.put("/health", response_model=MeOut)
def put_health(body: HealthIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    apply_health(db, user, body)
    db.commit()
    db.refresh(user)
    return me_out(user)


class GoalsIn(BaseModel):
    goals: list[str] = Field(max_length=3)


@router.put("/goals", response_model=MeOut)
def put_goals(body: GoalsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    bad = set(body.goals) - set(ref.goals)
    if bad:
        raise HTTPException(422, f"모르는 건강 목표: {sorted(bad)}")
    db.execute(delete(UserGoal).where(UserGoal.user_id == user.id))
    db.add_all(UserGoal(user_id=user.id, goal_id=g) for g in dict.fromkeys(body.goals))
    db.commit()
    db.refresh(user)
    return me_out(user)


@router.delete("", status_code=204)
def withdraw(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """회원 탈퇴: 회원과 그에 딸린 모든 정보(건강 정보, 영양제함, 주문, 리뷰 등)를 지운다."""
    db.delete(user)
    db.commit()


# ---------- 영양제함 ----------
class CabinetOut(BaseModel):
    item: ItemOut
    started_at: datetime
    days_per_pack: int | None
    reorder_alert: bool
    days_left: int | None


def cabinet_out(c: CabinetItem) -> CabinetOut | None:
    item = item_out(c.item_id)
    if not item:
        return None
    left = None
    if c.days_per_pack:
        started = c.started_at if c.started_at.tzinfo else c.started_at.replace(tzinfo=utcnow().tzinfo)
        left = max(0, c.days_per_pack - (utcnow() - started).days)
    return CabinetOut(item=item, started_at=c.started_at, days_per_pack=c.days_per_pack,
                      reorder_alert=c.reorder_alert, days_left=left)


@router.get("/cabinet", response_model=list[CabinetOut])
def list_cabinet(user: User = Depends(current_user)):
    return [x for x in map(cabinet_out, user.cabinet) if x]


class CabinetIn(BaseModel):
    days_per_pack: int | None = Field(default=None, gt=0, le=1000)
    reorder_alert: bool | None = None


@router.put("/cabinet/{item_id}", response_model=CabinetOut)
def put_cabinet(item_id: str, body: CabinetIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """넣기(없으면) + 고치기(한 통 일수, 재구매 알림)."""
    known_item(item_id)
    c = db.get(CabinetItem, (user.id, item_id))
    if not c:
        c = CabinetItem(user_id=user.id, item_id=item_id)
        db.add(c)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    return cabinet_out(c)


@router.delete("/cabinet/{item_id}", status_code=204)
def delete_cabinet(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(CabinetItem).where(CabinetItem.user_id == user.id, CabinetItem.item_id == item_id))
    db.commit()


@router.put("/cabinet-ingredients/{ingredient_id}", status_code=204)
def put_cabinet_ingredient(ingredient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if ingredient_id not in ref.ingredients:
        raise HTTPException(404, "모르는 성분입니다")
    if not db.get(CabinetIngredient, (user.id, ingredient_id)):
        db.add(CabinetIngredient(user_id=user.id, ingredient_id=ingredient_id))
        db.commit()


@router.delete("/cabinet-ingredients/{ingredient_id}", status_code=204)
def delete_cabinet_ingredient(ingredient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(CabinetIngredient).where(CabinetIngredient.user_id == user.id,
                                               CabinetIngredient.ingredient_id == ingredient_id))
    db.commit()


# ---------- 관심 ----------
@router.get("/wishlist", response_model=list[ItemOut])
def list_wishlist(user: User = Depends(current_user)):
    return [x for x in (item_out(w.item_id) for w in user.wishlist) if x]


@router.put("/wishlist/{item_id}", status_code=204)
def add_wishlist(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    known_item(item_id)
    if not db.get(WishlistItem, (user.id, item_id)):
        db.add(WishlistItem(user_id=user.id, item_id=item_id))
        db.commit()


@router.delete("/wishlist/{item_id}", status_code=204)
def delete_wishlist(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(WishlistItem).where(WishlistItem.user_id == user.id, WishlistItem.item_id == item_id))
    db.commit()


# ---------- 장바구니 ----------
class CartOut(BaseModel):
    item: ItemOut
    qty: int


class QtyIn(BaseModel):
    qty: int = Field(ge=1, le=99)
    add: bool = False          # true: 지금 수량에 더하기 (상세의 '장바구니' 버튼)


@router.get("/cart", response_model=list[CartOut])
def list_cart(user: User = Depends(current_user)):
    return [CartOut(item=i, qty=c.qty) for c in user.cart if (i := item_out(c.item_id))]


@router.put("/cart/{item_id}", response_model=CartOut)
def put_cart(item_id: str, body: QtyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    known_item(item_id)
    c = db.get(CartItem, (user.id, item_id))
    if c:
        c.qty = min(99, c.qty + body.qty) if body.add else body.qty
    else:
        c = CartItem(user_id=user.id, item_id=item_id, qty=body.qty)
        db.add(c)
    db.commit()
    return CartOut(item=item_out(item_id), qty=c.qty)


@router.delete("/cart/{item_id}", status_code=204)
def delete_cart(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(CartItem).where(CartItem.user_id == user.id, CartItem.item_id == item_id))
    db.commit()


# ---------- 주문 ----------
class AddressIn(BaseModel):
    recipient: str = Field(min_length=1, max_length=50)
    phone: str = Field(min_length=9, max_length=20, pattern=r"^[0-9+\- ]+$")
    zipcode: str | None = Field(default=None, max_length=10)
    address1: str = Field(min_length=2, max_length=200)
    address2: str | None = Field(default=None, max_length=100)


class AddressOut(AddressIn):
    pass


@router.get("/address", response_model=AddressOut | None)
def get_address(user: User = Depends(current_user)):
    a = user.address
    return AddressOut(recipient=a.recipient, phone=a.phone, zipcode=a.zipcode, address1=a.address1,
                      address2=a.address2) if a else None


def save_address(db: Session, user: User, body: AddressIn) -> None:
    a = user.address or Address(user_id=user.id)
    a.recipient, a.phone, a.zipcode = body.recipient.strip(), body.phone.strip(), body.zipcode
    a.address1, a.address2 = body.address1.strip(), (body.address2 or "").strip() or None
    if not user.address:
        db.add(a)


@router.put("/address", response_model=AddressOut)
def put_address(body: AddressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    save_address(db, user, body)
    db.commit()
    return get_address(user)


class OrderIn(BaseModel):
    address: AddressIn
    memo: str | None = Field(default=None, max_length=100)
    save_address: bool = True                   # 기본 배송지로 저장
    add_to_cabinet: bool = True                 # 산 상품을 내 영양제함에 넣기


class OrderLine(BaseModel):
    item: ItemOut | None
    item_id: str
    qty: int
    unit_price: int | None
    reviewed: bool = False                      # 이 상품에 내 후기가 있는지
    confirmed_at: datetime | None = None        # 이 상품을 받았다고 확정한 시각
    can_confirm: bool = False                   # 이 상품만 '받았어요'를 누를 수 있는지


class PaymentOut(BaseModel):
    id: str
    provider: str
    status: str                                 # ready / approved / failed / refunded / refund_failed
    amount: int                                 # 원
    card_num: str | None                        # 이니시스가 가린 카드번호
    appl_num: str | None                        # 승인번호
    approved_at: datetime | None
    refund_due_at: datetime | None              # 테스트 결제 자동 환불 예정 시각
    refunded_at: datetime | None
    error: str | None


class OrderOut(BaseModel):
    id: str
    status: str
    created_at: datetime
    shipped_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    address: AddressOut | None
    memo: str | None
    lines: list[OrderLine]
    can_cancel: bool
    can_confirm: bool
    total: int | None = None                    # 주문 금액 (원, 주문할 때 가격)
    payment: PaymentOut | None = None           # 마지막 결제 (승인·환불된 것 우선)


def payment_out(o: Order) -> PaymentOut | None:
    pays = sorted(o.payments, key=lambda p: (p.status in ("approved", "refunded", "refund_failed"), p.created_at))
    if not pays:
        return None
    p = pays[-1]
    return PaymentOut(id=p.id, provider=p.provider, status=p.status, amount=p.amount, card_num=p.card_num,
                      appl_num=p.appl_num, approved_at=p.approved_at, refund_due_at=p.refund_due_at,
                      refunded_at=p.refunded_at, error=p.error)


def order_out(o: Order, reviewed: set[str] = frozenset()) -> OrderOut:
    addr = AddressOut(recipient=o.recipient, phone=o.phone, zipcode=o.zipcode, address1=o.address1,
                      address2=o.address2) if o.recipient and o.phone and o.address1 else None
    prices = [i.unit_price for i in o.items]
    total = sum(i.unit_price * i.qty for i in o.items) if prices and all(p is not None for p in prices) else None
    return OrderOut(id=o.id, status=o.status, created_at=o.created_at, shipped_at=o.shipped_at,
                    delivered_at=o.delivered_at, cancelled_at=o.cancelled_at, address=addr, memo=o.memo,
                    lines=[OrderLine(item=item_out(i.item_id), item_id=i.item_id, qty=i.qty, unit_price=i.unit_price,
                                     reviewed=i.item_id in reviewed, confirmed_at=i.confirmed_at,
                                     can_confirm=o.status in ("paid", "shipping") and i.confirmed_at is None)
                           for i in o.items],
                    can_cancel=o.status == "paid", can_confirm=o.status in ("paid", "shipping"),
                    total=total, payment=payment_out(o))


def reviewed_items(db: Session, user: User) -> set[str]:
    return set(db.scalars(select(Review.item_id).where(Review.user_id == user.id)))


def my_order(db: Session, user: User, order_id: str) -> Order:
    o = db.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "주문을 찾을 수 없습니다")
    return o


@router.post("/orders", response_model=OrderOut, status_code=201)
def place_order(body: OrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """결제 없이 바로 '결제완료' 주문 (결제를 끈 개발 환경용). 산 상품은 영양제함에 넣을 수 있다.
    결제(PAYMENTS=inicis)가 켜진 운영(DEV_LOGIN=0)에서는 막는다: 주문은 /payments/inicis/prepare 로만 만든다."""
    from . import payments
    if payments.ENABLED and not DEV_LOGIN:
        raise HTTPException(409, "결제를 거쳐야 주문할 수 있어요")
    if not user.cart:
        raise HTTPException(400, "장바구니가 비어 있습니다")
    a = body.address
    order = Order(user_id=user.id, status="paid", recipient=a.recipient.strip(), phone=a.phone.strip(),
                  zipcode=a.zipcode, address1=a.address1.strip(), address2=(a.address2 or "").strip() or None,
                  memo=(body.memo or "").strip() or None)
    order.items = [OrderItem(item_id=c.item_id, qty=c.qty) for c in user.cart]
    db.add(order)
    if body.save_address:
        save_address(db, user, a)
    if body.add_to_cabinet:
        have = {c.item_id for c in user.cabinet}
        db.add_all(CabinetItem(user_id=user.id, item_id=c.item_id, source="order")
                   for c in user.cart if c.item_id not in have)
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.get("/orders", response_model=list[OrderOut])
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    done = reviewed_items(db, user)
    rows = db.scalars(select(Order).where(Order.user_id == user.id, Order.status != "pending")   # 결제창을 닫은 주문은 빼기
                      .order_by(Order.created_at.desc()))
    return [order_out(o, done) for o in rows]


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return order_out(my_order(db, user, order_id), reviewed_items(db, user))


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """결제완료(배송 전) 주문만 취소."""
    o = my_order(db, user, order_id)
    if o.status != "paid":
        raise HTTPException(409, "배송이 시작된 주문은 취소할 수 없어요")
    paid = [p for p in o.payments if p.status == "approved"]
    if paid:                                         # 카드 결제한 주문: 결제를 취소(환불)한다
        from .payments import refund
        if not refund(db, paid[-1], "주문 취소"):
            raise HTTPException(502, paid[-1].error or "결제를 취소하지 못했어요. 잠시 뒤 다시 시도해 주세요")
        db.refresh(o)
        return order_out(o, reviewed_items(db, user))
    o.status, o.cancelled_at = "cancelled", utcnow()
    db.commit()
    return order_out(o, reviewed_items(db, user))


@router.post("/orders/{order_id}/confirm", response_model=OrderOut)
def confirm_order(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """받았어요(구매 확정) → 배송완료. 이때부터 후기를 쓸 수 있다."""
    o = my_order(db, user, order_id)
    if o.status not in ("paid", "shipping"):
        raise HTTPException(409, "이미 끝났거나 취소된 주문이에요")
    now = utcnow()
    for line in o.items:
        line.confirmed_at = line.confirmed_at or now
    o.status, o.delivered_at = "delivered", now
    o.shipped_at = o.shipped_at or o.delivered_at
    db.commit()
    return order_out(o, reviewed_items(db, user))


@router.post("/orders/{order_id}/items/{item_id}/confirm", response_model=OrderOut)
def confirm_line(order_id: str, item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """상품 하나만 받았어요(구매 확정). 이 상품은 바로 후기를 쓸 수 있고, 모든 상품이 확정되면 주문이 배송완료가 된다."""
    o = my_order(db, user, order_id)
    if o.status not in ("paid", "shipping"):
        raise HTTPException(409, "이미 끝났거나 취소된 주문이에요")
    line = next((i for i in o.items if i.item_id == item_id), None)
    if not line:
        raise HTTPException(404, "이 주문에 없는 상품이에요")
    if line.confirmed_at:
        raise HTTPException(409, "이미 확정한 상품이에요")
    now = utcnow()
    line.confirmed_at = now
    o.shipped_at = o.shipped_at or now
    if all(i.confirmed_at for i in o.items):
        o.status, o.delivered_at = "delivered", now
    elif o.status == "paid":
        o.status = "shipping"                    # 하나라도 받았으면 배송은 시작된 것
    db.commit()
    return order_out(o, reviewed_items(db, user))


@router.post("/orders/{order_id}/ship", response_model=OrderOut)
def ship_order(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """(개발용) 판매자 쪽 '배송 시작'을 흉내 낸다. 운영(DEV_LOGIN=0)에서는 없다."""
    if not DEV_LOGIN:
        raise HTTPException(404, "not found")
    o = my_order(db, user, order_id)
    if o.status != "paid":
        raise HTTPException(409, "결제완료 상태에서만 배송을 시작할 수 있어요")
    o.status, o.shipped_at = "shipping", utcnow()
    db.commit()
    return order_out(o, reviewed_items(db, user))


@router.post("/orders/{order_id}/reorder", status_code=204)
def reorder(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """다시 담기: 이 주문의 상품을 장바구니에 넣는다 (이미 있으면 수량을 더함, 최대 99)."""
    o = my_order(db, user, order_id)
    cart = {c.item_id: c for c in user.cart}
    for line in o.items:
        if line.item_id not in bundle.by_id:
            continue
        if line.item_id in cart:
            cart[line.item_id].qty = min(99, cart[line.item_id].qty + line.qty)
        else:
            db.add(CartItem(user_id=user.id, item_id=line.item_id, qty=line.qty))
    db.commit()


def delivered_item_ids(db: Session, user: User) -> set[str]:
    """받았다고 확정한 상품 (상품 단위 확정 + 예전처럼 주문 전체가 배송완료된 것). 이 상품들만 후기를 쓸 수 있다."""
    return set(db.scalars(select(OrderItem.item_id).join(Order, Order.id == OrderItem.order_id)
                          .where(Order.user_id == user.id, Order.status.in_(("paid", "shipping", "delivered")),
                                 (OrderItem.confirmed_at.is_not(None)) | (Order.status == "delivered"))))


class ReviewableOut(BaseModel):
    item: ItemOut
    order_id: str
    delivered_at: datetime | None


@router.get("/reviewable", response_model=list[ReviewableOut])
def reviewable(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """배송이 끝났는데 아직 후기를 안 쓴 상품 (마이페이지 '후기 쓰기')."""
    done = reviewed_items(db, user)
    out, seen = [], set()
    rows = db.scalars(select(Order).where(Order.user_id == user.id, Order.status.in_(("shipping", "delivered")))
                      .order_by(Order.created_at.desc()))
    for o in rows:
        for line in o.items:
            got = line.confirmed_at or (o.delivered_at if o.status == "delivered" else None)
            it = item_out(line.item_id) if got else None
            if it and line.item_id not in done and line.item_id not in seen:
                seen.add(line.item_id)
                out.append(ReviewableOut(item=it, order_id=o.id, delivered_at=got))
    return out


class MyReviewOut(BaseModel):
    id: str
    item: ItemOut | None
    item_id: str
    rating: int
    text: str
    created_at: datetime


@router.get("/reviews", response_model=list[MyReviewOut])
def my_reviews(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Review).where(Review.user_id == user.id).order_by(Review.created_at.desc()))
    return [MyReviewOut(id=r.id, item=item_out(r.item_id), item_id=r.item_id, rating=r.rating, text=r.text,
                        created_at=r.created_at) for r in rows]
