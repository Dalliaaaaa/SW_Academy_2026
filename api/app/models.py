"""회원 DB 테이블. 상품은 DB에 두지 않는다: item_id 는 SPiKE 번들(items.csv)의 ID를 그대로 참조한다.

users ─┬─ auth_identities   (카카오·네이버·구글·이메일 로그인 수단, 여러 개 가능)
       ├─ sessions          (로그인 토큰; 토큰 원문은 저장하지 않고 해시만)
       ├─ health_profiles   (민감정보: 알레르기·임신 등. 별도 동의가 있을 때만 행이 있다)
       ├─ user_goals        (건강 목표)
       ├─ cabinet_items     (내 영양제함 = 지금 먹는 영양제)
       ├─ cabinet_ingredients (제품 없이 성분만 입력한 것)
       ├─ wishlist_items    (관심)
       ├─ cart_items        (장바구니)
       ├─ addresses         (기본 배송지, 첫 주문 때)
       ├─ orders ── order_items (배송지는 주문마다 그대로 남김)
       └─ reviews
oauth_states                (소셜 로그인 왕복 중 잠깐 쓰는 값; 회원과 무관)
signup_tickets              (소셜 로그인은 됐지만 아직 가입 정보를 안 낸 사람; 30분 뒤 사라짐, 회원 아님)

회원(users 행)은 가입 화면에서 약관 동의와 기본 정보를 낸 순간에만 생긴다 (terms_agreed_at).
회원 탈퇴(users 행 삭제) 시 나머지는 모두 함께 지워진다 (ON DELETE CASCADE).
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


def user_fk():
    return ForeignKey("users.id", ondelete="CASCADE")


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str | None] = mapped_column(String(50))
    sex: Mapped[str | None] = mapped_column(String(10))                   # female / male
    birth_date: Mapped[datetime | None] = mapped_column(Date)
    email: Mapped[str | None] = mapped_column(String(255))               # 연락·알림용 (로그인 수단과 별개)
    nickname: Mapped[str | None] = mapped_column(String(20))             # 후기에 보이는 이름 (2~12자)
    nickname_key: Mapped[str | None] = mapped_column(String(20))       # 소문자: 같은 닉네임 막기
    terms_agreed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # 필수 약관 동의 = 가입 완료
    model_user_id: Mapped[str | None] = mapped_column(String(64), index=True)  # SPiKE user_ids.txt 의 ID (재학습 뒤)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    __table_args__ = (UniqueConstraint("nickname_key", name="uq_users_nickname_key"), CheckConstraint("sex IN ('female','male') OR sex IS NULL", name="ck_users_sex"),)

    identities: Mapped[list["AuthIdentity"]] = relationship(back_populates="user", cascade="all, delete-orphan",
                                                            passive_deletes=True)
    health: Mapped["HealthProfile | None"] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                          uselist=False)
    goals: Mapped[list["UserGoal"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    cabinet: Mapped[list["CabinetItem"]] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                        order_by="CabinetItem.added_at")
    cabinet_ingredients: Mapped[list["CabinetIngredient"]] = relationship(cascade="all, delete-orphan",
                                                                          passive_deletes=True)
    wishlist: Mapped[list["WishlistItem"]] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                          order_by="WishlistItem.added_at")
    cart: Mapped[list["CartItem"]] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                  order_by="CartItem.added_at")
    address: Mapped["Address | None"] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                     uselist=False)


class AuthIdentity(Base):
    """로그인 수단. provider + provider_user_id 가 하나의 계정. 이메일은 provider='email', id=이메일 주소."""
    __tablename__ = "auth_identities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(user_fk(), index=True)
    provider: Mapped[str] = mapped_column(String(20))                    # email / kakao / naver / google
    provider_user_id: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str | None] = mapped_column(String(255))       # email 만
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[User] = relationship(back_populates="identities")
    __table_args__ = (UniqueConstraint("provider", "provider_user_id"),
                      CheckConstraint("provider IN ('email','kakao','naver','google')", name="ck_identity_provider"))


class LoginSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)   # sha256(token)
    user_id: Mapped[str] = mapped_column(user_fk(), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class HealthProfile(Base):
    """민감정보(개인정보보호법상 건강 정보). 별도 동의가 있을 때만 행이 있고, 동의를 철회하면 행을 지운다."""
    __tablename__ = "health_profiles"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str] = mapped_column(String(20), default="2026-12")
    allergens: Mapped[list] = mapped_column(JSON, default=list)          # allergens.csv 의 allergen_id
    pregnancy: Mapped[str] = mapped_column(String(12), default="none")   # none / planning / pregnant / lactating
    vegan: Mapped[bool] = mapped_column(Boolean, default=False)
    on_medication: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    __table_args__ = (CheckConstraint("pregnancy IN ('none','planning','pregnant','lactating')",
                                      name="ck_health_pregnancy"),)


class UserGoal(Base):
    __tablename__ = "user_goals"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    goal_id: Mapped[str] = mapped_column(String(40), primary_key=True)   # health_goals.csv 의 goal_id
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CabinetItem(Base):
    """내 영양제함. 추천에서 '사용자가 산 상품'처럼 쓰인다 (요청서 기타 1-2)."""
    __tablename__ = "cabinet_items"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    days_per_pack: Mapped[int | None] = mapped_column(Integer)           # 한 통에 며칠분 (남은 날짜 계산)
    reorder_alert: Mapped[bool] = mapped_column(Boolean, default=False)  # 재구매 알림 (기본 끔)
    source: Mapped[str] = mapped_column(String(10), default="manual")    # manual / order / signup
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (CheckConstraint("days_per_pack IS NULL OR days_per_pack > 0", name="ck_cabinet_days"),)


class CabinetIngredient(Base):
    """제품을 못 찾아 성분만 입력한 경우."""
    __tablename__ = "cabinet_ingredients"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    ingredient_id: Mapped[str] = mapped_column(String(64), primary_key=True)   # ingredients.csv
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WishlistItem(Base):
    __tablename__ = "wishlist_items"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CartItem(Base):
    __tablename__ = "cart_items"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    qty: Mapped[int] = mapped_column(Integer, default=1)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (CheckConstraint("qty BETWEEN 1 AND 99", name="ck_cart_qty"),)


# 결제 대기 → 결제완료 → 배송중 → 배송완료 / 취소 / 환불됨 (테스트 결제는 몇 분 뒤 자동 환불, payments.py)
ORDER_STATUSES = ("pending", "paid", "shipping", "delivered", "cancelled", "refunded")


class Order(Base):
    """주문. 배송지는 주문할 때의 값을 그대로 남긴다 (나중에 기본 배송지를 바꿔도 이 주문은 그대로).
    재학습 때 interactions.jsonl 로 내보내는 원본 (tools/export_interactions.py, 취소 주문은 뺀다)."""
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(user_fk(), index=True)
    status: Mapped[str] = mapped_column(String(12), default="paid")
    recipient: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(20))
    zipcode: Mapped[str | None] = mapped_column(String(10))
    address1: Mapped[str | None] = mapped_column(String(200))
    address2: Mapped[str | None] = mapped_column(String(100))
    memo: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    __table_args__ = (CheckConstraint("status IN ('pending','paid','shipping','delivered','cancelled','refunded')",
                                      name="ck_order_status"),)
    payments: Mapped[list["Payment"]] = relationship(cascade="all, delete-orphan", passive_deletes=True,
                                                     order_by="Payment.created_at")


class OrderItem(Base):
    __tablename__ = "order_items"
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    qty: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int | None] = mapped_column(Integer)              # 가격 데이터가 생기면 (원)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))   # 이 상품 '받았어요'(구매 확정)


class Payment(Base):
    """결제 시도 (KG이니시스). ready → approved → refunded (테스트: refund_due_at 에 자동 환불) / failed / refund_failed.
    카드번호는 이니시스가 가린 값(앞 6자리·뒤 몇 자리)만 저장한다."""
    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(user_fk())
    provider: Mapped[str] = mapped_column(String(20), default="inicis")
    mid: Mapped[str] = mapped_column(String(20))
    oid: Mapped[str] = mapped_column(String(40), unique=True)        # 이니시스 주문번호 (결제 시도마다 새로)
    amount: Mapped[int] = mapped_column(Integer)                     # 원
    status: Mapped[str] = mapped_column(String(16), default="ready")
    tid: Mapped[str | None] = mapped_column(String(64))
    pay_method: Mapped[str | None] = mapped_column(String(20))
    card_name: Mapped[str | None] = mapped_column(String(40))
    card_num: Mapped[str | None] = mapped_column(String(40))
    appl_num: Mapped[str | None] = mapped_column(String(20))         # 승인번호
    error: Mapped[str | None] = mapped_column(String(300))
    raw: Mapped[dict | None] = mapped_column(JSON)                   # 승인·취소 응답 (카드번호는 이니시스가 가린 값)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refund_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("status IN ('ready','approved','failed','refunded','refund_failed')",
                                      name="ck_payment_status"),
                      Index("ix_payments_refund_due", "status", "refund_due_at"))


class Review(Base):
    """상품 리뷰. 웹에서 쓰는 리뷰는 회원 한 명이 상품마다 하나 (main.py 가 막는다).
    데이터셋(아마존)에서 가져온 리뷰는 같은 상품에 여러 개일 수 있다 (같은 사람이 여러 번 리뷰함, 마이그레이션 0005)."""
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(user_fk(), index=True)
    item_id: Mapped[str] = mapped_column(String(64), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    user: Mapped[User] = relationship()
    __table_args__ = (Index("ix_reviews_user_item", "user_id", "item_id"),
                      CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"))


class OAuthState(Base):
    """소셜 로그인 왕복 중 잠깐 쓰는 값. 로그인 시작 때 만들고, 돌아오면 확인 후 지운다 (10분 유효).
    다른 사이트가 우리 콜백을 위조해 부르는 것(CSRF)을 막는다."""
    __tablename__ = "oauth_states"
    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(20))
    next_path: Mapped[str] = mapped_column(String(255), default="/")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Address(Base):
    """기본 배송지 (회원당 하나). 가입 때가 아니라 첫 주문 때 받는다."""
    __tablename__ = "addresses"
    user_id: Mapped[str] = mapped_column(user_fk(), primary_key=True)
    recipient: Mapped[str] = mapped_column(String(50))
    phone: Mapped[str] = mapped_column(String(20))
    zipcode: Mapped[str | None] = mapped_column(String(10))
    address1: Mapped[str] = mapped_column(String(200))
    address2: Mapped[str | None] = mapped_column(String(100))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SignupTicket(Base):
    """소셜 로그인으로 처음 온 사람. 가입 화면을 다 내야 회원(users)이 되고, 이 행은 지워진다."""
    __tablename__ = "signup_tickets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)   # sha256(ticket)
    provider: Mapped[str] = mapped_column(String(20))
    provider_user_id: Mapped[str] = mapped_column(String(255))
    name: Mapped[str | None] = mapped_column(String(50))                    # 가입 화면에 미리 채울 값들
    email: Mapped[str | None] = mapped_column(String(255))                  # 네이버는 '연락처 이메일': 계정마다 고유하지 않다
    nickname: Mapped[str | None] = mapped_column(String(20))
    sex: Mapped[str | None] = mapped_column(String(10))
    birth_date: Mapped[datetime | None] = mapped_column(Date)
    next_path: Mapped[str] = mapped_column(String(255), default="/")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
