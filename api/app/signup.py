"""회원가입. 가입 화면의 정보(약관 동의·이메일·이름·성별·생년월일·유의사항)를 한 번에 받아야 회원이 생긴다.

두 갈래
- 이메일 가입: email + password (로그인 수단 = 이메일)
- 소셜 첫 가입: ticket (카카오·네이버·구글 로그인 뒤 받은 가입 대기표) + 연락용 email, 비밀번호 없음

이미 이메일로 가입한 사람이 카카오로 처음 로그인했다면, 가입하지 않고 기존 계정에 연결한다 (/auth/link).
"""

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import TokenOut, aware, current_user, issue_session, optional_user
from .db import get_db
from .me import HealthIn, MeOut, apply_health, me_out, nickname_problem, set_nickname
from .models import AuthIdentity, SignupTicket, User, utcnow
from .security import hash_password, token_hash

router = APIRouter(prefix="/auth", tags=["signup"])

PROVIDER_KO = {"kakao": "카카오", "naver": "네이버", "google": "구글"}


def find_ticket(db: Session, ticket: str) -> SignupTicket:
    t = db.get(SignupTicket, token_hash(ticket))
    if not t or aware(t.expires_at) < utcnow():
        raise HTTPException(410, "가입 시간이 지났어요. 간편로그인을 다시 해 주세요")
    return t


def email_account(db: Session, email: str) -> AuthIdentity | None:
    return db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                AuthIdentity.provider_user_id == email))


class TicketOut(BaseModel):
    provider: str
    name: str | None
    nickname: str | None
    email: str | None
    sex: str | None
    birth_date: date | None
    expires_at: datetime
    existing: str | None = None       # 같은 이메일로 가입한 회원이 있으면 가린 이메일 (ju***@naver.com)


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:2]}***@{domain}"


def same_email_member(db: Session, email: str | None) -> bool:
    """같은 이메일 회원이 있나. 안내에만 쓰고, 연결은 그 계정으로 로그인해야만 한다 (이메일은 본인 확인이 아님)."""
    if not email:
        return False
    return bool(email_account(db, email) or db.scalar(select(User.id).where(User.email == email, User.terms_agreed_at.is_not(None))))


@router.get("/signup/{ticket}", response_model=TicketOut)
def get_ticket(ticket: str, db: Session = Depends(get_db)):
    """가입 화면이 "카카오 계정으로 가입 중"을 보여 주고 이름을 미리 채울 때."""
    t = find_ticket(db, ticket)
    return TicketOut(provider=t.provider, name=t.name, nickname=t.nickname, email=t.email, sex=t.sex, birth_date=t.birth_date,
                     expires_at=t.expires_at, existing=mask_email(t.email) if same_email_member(db, t.email) else None)


@router.delete("/signup/{ticket}", status_code=204)
def cancel_ticket(ticket: str, db: Session = Depends(get_db)):
    """새로 가입하지 않기: 대기표를 지운다 (회원 정보는 원래 없다)."""
    t = db.get(SignupTicket, token_hash(ticket))
    if t:
        db.delete(t)
        db.commit()


class SignupIn(BaseModel):
    ticket: str | None = None                    # 소셜 첫 가입이면
    email: EmailStr                              # 이메일 가입은 로그인 아이디, 소셜 가입은 연락용
    password: str | None = Field(default=None, max_length=128)
    agree_terms: bool                            # [필수] 이용약관·개인정보 수집·이용
    name: str = Field(min_length=1, max_length=50)
    nickname: str = Field(min_length=2, max_length=20)   # 후기에 보이는 이름
    sex: Literal["female", "male"] | None = None
    birth_date: date | None = None
    health: HealthIn | None = None               # [선택] 건강 정보 (동의했을 때만 저장)


@router.post("/signup", response_model=TokenOut, status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if not body.agree_terms:
        raise HTTPException(422, "필수 약관에 동의해야 가입할 수 있어요")
    problem = nickname_problem(db, body.nickname.strip())
    if problem:
        raise HTTPException(409 if "이미" in problem else 422, problem)
    email = body.email.lower()
    existing = email_account(db, email)

    if body.ticket:
        t = find_ticket(db, body.ticket)
        if existing:
            raise HTTPException(409, "이미 이 이메일로 가입한 계정이 있어요. '이미 가입했어요'로 그 계정에 연결해 주세요")
        if db.scalar(select(AuthIdentity).where(AuthIdentity.provider == t.provider,
                                                AuthIdentity.provider_user_id == t.provider_user_id)):
            raise HTTPException(409, f"이 {PROVIDER_KO[t.provider]} 계정은 이미 가입돼 있어요. 로그인해 주세요")
        identity = AuthIdentity(provider=t.provider, provider_user_id=t.provider_user_id, last_login_at=utcnow())
        db.delete(t)
    else:
        if not body.password or len(body.password) < 8:
            raise HTTPException(422, "비밀번호를 8자 이상 입력해 주세요")
        if existing:
            raise HTTPException(409, "이미 가입한 이메일이에요. 로그인해 주세요")
        identity = AuthIdentity(provider="email", provider_user_id=email,
                                password_hash=hash_password(body.password), last_login_at=utcnow())

    user = User(name=body.name.strip(), sex=body.sex, birth_date=body.birth_date, email=email,
                terms_agreed_at=utcnow())
    set_nickname(db, user, body.nickname.strip())
    db.add(user)
    db.flush()
    identity.user_id = user.id
    db.add(identity)
    if body.health:
        apply_health(db, user, body.health)
    return TokenOut(token=issue_session(db, user), user_id=user.id, is_new=True)


class NickCheck(BaseModel):
    ok: bool
    reason: str | None


@router.get("/nickname-check", response_model=NickCheck)
def nickname_check(nickname: str, db: Session = Depends(get_db),
                   user: User | None = Depends(optional_user)):
    """가입·정보 수정 화면에서 바로 확인 (내 지금 닉네임은 쓸 수 있음으로 본다)."""
    problem = nickname_problem(db, nickname.strip(), user)
    return NickCheck(ok=problem is None, reason=problem)


class LinkIn(BaseModel):
    ticket: str


@router.post("/link", response_model=MeOut)
def link(body: LinkIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """이미 가입한 회원이 처음 쓰는 간편로그인을 자기 계정에 연결한다 (로그인한 상태에서)."""
    t = find_ticket(db, body.ticket)
    other = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == t.provider,
                                                 AuthIdentity.provider_user_id == t.provider_user_id))
    if other and other.user_id != user.id:
        raise HTTPException(409, f"이 {PROVIDER_KO[t.provider]} 계정은 다른 회원에 연결돼 있어요")
    if any(i.provider == t.provider for i in user.identities) and not other:
        raise HTTPException(409, f"이 계정에는 이미 다른 {PROVIDER_KO[t.provider]} 계정이 연결돼 있어요")
    if not other:
        db.add(AuthIdentity(user_id=user.id, provider=t.provider, provider_user_id=t.provider_user_id,
                            last_login_at=utcnow()))
    db.delete(t)
    db.commit()
    db.refresh(user)
    return me_out(user)
