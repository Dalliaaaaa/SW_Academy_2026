"""카카오·네이버·구글 로그인 (OAuth 2.0 인가 코드 방식).

흐름
  1. 웹앱 버튼 → GET /auth/{provider}/start?next=/cart
     서버가 state(일회용 값)를 DB에 저장하고 각 서비스 로그인 화면으로 보낸다.
  2. 사용자가 로그인·동의 → 서비스가 GET /auth/{provider}/callback?code=…&state=… 로 돌려보낸다.
  3. 서버가 state 를 확인하고, code 로 액세스 토큰을 받고, 토큰으로 사용자 고유번호를 받는다.
  4. auth_identities 에서 (provider, 고유번호)로 가입한 회원을 찾는다.
     - 있으면 우리 로그인 토큰 발급 → {WEB_URL}/auth/callback#token=…&next=/cart
     - 없으면 회원을 만들지 않고 가입 대기표 발급 → {WEB_URL}/auth/callback#signup=…&provider=kakao
       웹앱이 "새로 가입할까요?"를 묻고, 가입 화면을 다 내야(/auth/signup) 회원이 된다.
     (값은 # 뒤라 서버 로그에 남지 않는다)

설정 (환경 변수, 없으면 그 버튼은 개발용 로그인으로 동작):
  KAKAO_CLIENT_ID (REST API 키), KAKAO_CLIENT_SECRET (새 앱은 기본으로 켜져 있어 필요)
  NAVER_CLIENT_ID, NAVER_CLIENT_SECRET
  GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
  PUBLIC_API_URL  이 서버의 바깥 주소 (기본 http://localhost:8000). 콜백 주소 = {PUBLIC_API_URL}/auth/{provider}/callback
  WEB_URL         웹앱 주소 (기본 http://localhost:3000)
"""

import os
import secrets
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .auth import DEV_LOGIN, social_login
from .db import get_db
from .models import OAuthState, utcnow

STATE_MINUTES = 10


@dataclass(frozen=True)
class Provider:
    name: str
    authorize_url: str
    token_url: str
    userinfo_url: str
    scope: str | None

    @property
    def client_id(self) -> str | None:
        return os.getenv(f"{self.name.upper()}_CLIENT_ID")

    @property
    def client_secret(self) -> str | None:
        return os.getenv(f"{self.name.upper()}_CLIENT_SECRET")

    @property
    def configured(self) -> bool:
        if self.name == "kakao":                     # 카카오는 secret 이 선택
            return bool(self.client_id)
        return bool(self.client_id and self.client_secret)

    def parse_user(self, data: dict) -> tuple[str, dict]:
        """(고유번호, 가입 화면에 미리 채울 값). 서비스마다 응답 모양이 다르다.
        회원은 고유번호로만 구분한다. 이메일은 미리 채우기와 '이미 가입한 계정' 안내에만 쓴다
        (네이버 이메일은 사용자가 적어 둔 연락처 이메일이라 계정마다 고유하지 않다)."""
        if self.name == "kakao":
            acc = data.get("kakao_account") or {}
            email = acc.get("email") if acc.get("is_email_valid", True) and acc.get("is_email_verified", True) else None
            by, bd = acc.get("birthyear"), acc.get("birthday")             # "1994", "0512" (비즈 앱 + 심사 후)
            nick = (acc.get("profile") or {}).get("nickname")
            return str(data["id"]), dict(name=acc.get("name") or nick, nickname=nick,
                                         email=email, sex=acc.get("gender"),
                                         birth=f"{by}-{bd[:2]}-{bd[2:]}" if by and bd and len(bd) == 4 else None)
        if self.name == "naver":
            r = data.get("response") or {}
            g = {"F": "female", "M": "male"}.get(r.get("gender") or "")
            by, bd = r.get("birthyear"), r.get("birthday")                  # "1994", "05-12"
            return str(r["id"]), dict(name=r.get("name") or r.get("nickname"), nickname=r.get("nickname"),
                                      email=r.get("email"), sex=g,
                                      birth=f"{by}-{bd}" if by and bd else None)
        email = data.get("email") if data.get("email_verified") else None   # google (OpenID Connect)
        return str(data["sub"]), dict(name=data.get("name"), nickname=data.get("given_name"), email=email,
                                      sex=None, birth=None)


PROVIDERS = {
    "kakao": Provider("kakao", "https://kauth.kakao.com/oauth/authorize", "https://kauth.kakao.com/oauth/token",
                      "https://kapi.kakao.com/v2/user/me", None),
    "naver": Provider("naver", "https://nid.naver.com/oauth2.0/authorize", "https://nid.naver.com/oauth2.0/token",
                      "https://openapi.naver.com/v1/nid/me", None),
    "google": Provider("google", "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token",
                       "https://openidconnect.googleapis.com/v1/userinfo", "openid email profile"),
}

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("uvicorn.error")

# 테스트에서 가짜 서버로 바꿀 수 있게 HTTP 클라이언트를 한곳에서 만든다
http_client_factory = lambda: httpx.Client(timeout=10)  # noqa: E731


def api_url() -> str:
    return os.getenv("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")


def web_url() -> str:
    return os.getenv("WEB_URL", "http://localhost:3000").rstrip("/")


def redirect_uri(p: Provider) -> str:
    return f"{api_url()}/auth/{p.name}/callback"


def provider(name: str) -> Provider:
    p = PROVIDERS.get(name)
    if not p:
        raise HTTPException(404, "kakao, naver, google 중 하나")
    return p


def safe_next(next_path: str | None) -> str:
    """로그인 뒤 돌아갈 곳은 우리 웹앱 안의 경로만 (다른 사이트로 보내는 공격 방지)."""
    if not next_path or not next_path.startswith("/") or next_path.startswith("//"):
        return "/"
    return next_path[:255]


def back_to_web(**params) -> RedirectResponse:
    return RedirectResponse(f"{web_url()}/auth/callback#{urlencode(params)}", status_code=302)


@router.get("/providers")
def providers():
    """웹앱이 버튼을 그릴 때: 어느 로그인이 실제로 연결됐는지."""
    return {name: {"configured": p.configured, "dev_fallback": (not p.configured) and DEV_LOGIN}
            for name, p in PROVIDERS.items()}


# 우리 서비스에서 로그아웃한 다음 첫 로그인: 브라우저에 남은 카카오·네이버·구글 로그인을 그냥 쓰지 않고
# 계정을 다시 확인하게 한다 (공용 PC 에서 앞사람 계정으로 들어가는 것 막기). 동의 화면과는 별개.
REAUTH = {"kakao": {"prompt": "login"}, "naver": {"auth_type": "reauthenticate"}, "google": {"prompt": "select_account"}}


@router.get("/{name}/start")
def start(name: str, next: str | None = None, reauth: bool = False, db: Session = Depends(get_db)):
    p = provider(name)
    if not p.configured:
        raise HTTPException(503, f"{name} 로그인 키가 설정되지 않았습니다 ({name.upper()}_CLIENT_ID)")
    db.execute(delete(OAuthState).where(OAuthState.created_at < utcnow() - timedelta(minutes=STATE_MINUTES)))
    state = secrets.token_urlsafe(24)
    db.add(OAuthState(state=state, provider=name, next_path=safe_next(next)))
    db.commit()
    q = {"response_type": "code", "client_id": p.client_id, "redirect_uri": redirect_uri(p), "state": state}
    if p.scope:
        q["scope"] = p.scope
    if reauth:
        q.update(REAUTH[name])
    return RedirectResponse(f"{p.authorize_url}?{urlencode(q)}", status_code=302)


@router.get("/{name}/callback")
def callback(name: str, code: str | None = None, state: str | None = None, error: str | None = None,
             db: Session = Depends(get_db)):
    p = provider(name)
    st = db.get(OAuthState, state) if state else None
    if st:
        db.delete(st)                                    # 일회용
        db.commit()
    if error:                                            # 사용자가 취소했거나 동의하지 않음
        return back_to_web(error=error)
    created = st.created_at if st and st.created_at.tzinfo else (st.created_at.replace(tzinfo=utcnow().tzinfo) if st else None)
    if not st or st.provider != name or not code or created < utcnow() - timedelta(minutes=STATE_MINUTES):
        return back_to_web(error="invalid_state")

    data = {"grant_type": "authorization_code", "client_id": p.client_id, "code": code,
            "redirect_uri": redirect_uri(p)}
    if p.client_secret:
        data["client_secret"] = p.client_secret
    if name == "naver":
        data["state"] = state
    try:
        with http_client_factory() as http:
            tok = http.post(p.token_url, data=data, headers={"Accept": "application/json"})
            tok.raise_for_status()
            access = tok.json()["access_token"]
            me = http.get(p.userinfo_url, headers={"Authorization": f"Bearer {access}"})
            me.raise_for_status()
            uid, info = p.parse_user(me.json())
    except httpx.HTTPStatusError as e:
        # 키·시크릿·콜백 주소가 틀리면 여기로 온다. 서비스가 돌려준 이유를 터미널에 남긴다 (토큰 값은 남기지 않음)
        log.warning("%s 로그인 실패: %s %s → %s %s", name, e.request.method, e.request.url.path,
                    e.response.status_code, e.response.text[:300])
        return back_to_web(error="provider_error")
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("%s 로그인 실패: %r", name, e)
        return back_to_web(error="provider_error")

    r = social_login(db, name, uid, info, st.next_path)
    if r.signup_ticket:      # 처음 온 계정: 회원은 아직 없다. 웹앱이 "새로 가입할까요?"를 묻는다
        return back_to_web(signup=r.signup_ticket, provider=name, next=st.next_path)
    return back_to_web(token=r.token, next=st.next_path)
