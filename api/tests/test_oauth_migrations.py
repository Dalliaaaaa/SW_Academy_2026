"""소셜 로그인(가짜 카카오·네이버·구글 서버로)과 마이그레이션."""

from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app import oauth
from app.main import app

FAKE = {
    "kakao": {"id": 1234567890, "kakao_account": {"profile": {"nickname": "카카오지은"}}},
    "naver": {"resultcode": "00", "response": {"id": "nv-abc", "name": "네이버지은"}},
    "google": {"sub": "g-112233", "name": "Google Jieun"},
}


@pytest.fixture()
def client(monkeypatch):
    for p in ("KAKAO", "NAVER", "GOOGLE"):
        monkeypatch.setenv(f"{p}_CLIENT_ID", f"{p.lower()}-id")
        monkeypatch.setenv(f"{p}_CLIENT_SECRET", f"{p.lower()}-secret")
    monkeypatch.setenv("WEB_URL", "http://web.test")
    monkeypatch.setenv("PUBLIC_API_URL", "http://api.test")
    seen = []

    def handler(request: httpx.Request):
        seen.append(request)
        host = request.url.host
        if request.method == "POST":                       # token endpoint
            body = parse_qs(request.content.decode())
            assert body["code"] == ["good-code"] and body["grant_type"] == ["authorization_code"]
            return httpx.Response(200, json={"access_token": "provider-token"})
        assert request.headers["Authorization"] == "Bearer provider-token"
        name = {"kapi.kakao.com": "kakao", "openapi.naver.com": "naver"}.get(host, "google")
        return httpx.Response(200, json=FAKE[name])

    monkeypatch.setattr(oauth, "http_client_factory", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    with TestClient(app) as c:
        c.seen = seen
        yield c


def start(client, name, next_path="/cart"):
    r = client.get(f"/auth/{name}/start", params={"next": next_path}, follow_redirects=False)
    assert r.status_code == 302
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert q["redirect_uri"] == [f"http://api.test/auth/{name}/callback"]
    return q["state"][0], r.headers["location"]


def fragment(r) -> dict:
    loc = r.headers["location"]
    assert loc.startswith("http://web.test/auth/callback#")
    return {k: v[0] for k, v in parse_qs(loc.split("#", 1)[1]).items()}


@pytest.mark.parametrize("name", ["kakao", "naver", "google"])
def test_social_login_creates_then_reuses_account(client, name):
    state, url = start(client, name)
    assert url.startswith(oauth.PROVIDERS[name].authorize_url)
    r = client.get(f"/auth/{name}/callback", params={"code": "good-code", "state": state}, follow_redirects=False)
    f = fragment(r)
    if "signup" in f:                  # 처음: 회원이 아니라 가입 대기표. 가입 화면을 내야 회원이 된다
        assert f["provider"] == name and f["next"] == "/cart" and "token" not in f
        t = client.get(f"/auth/signup/{f['signup']}").json()
        assert t["provider"] == name and t["name"]
        s = client.post("/auth/signup", json={"ticket": f["signup"], "email": f"{name}@example.com", "agree_terms": True,
                                              "name": t["name"], "nickname": f"{name}_user", "sex": "male"})
        assert s.status_code == 201
        f = fragment(client.get(f"/auth/{name}/callback",
                                params={"code": "good-code", "state": start(client, name)[0]}, follow_redirects=False))
    me = client.get("/me", headers={"Authorization": f"Bearer {f['token']}"}).json()
    assert me["providers"] == [name] and me["name"]
    state2, _ = start(client, name)
    f2 = fragment(client.get(f"/auth/{name}/callback", params={"code": "good-code", "state": state2}, follow_redirects=False))
    assert client.get("/me", headers={"Authorization": f"Bearer {f2['token']}"}).json()["id"] == me["id"]


def test_state_is_single_use_and_checked(client):
    state, _ = start(client, "kakao")
    ok = client.get("/auth/kakao/callback", params={"code": "good-code", "state": state}, follow_redirects=False)
    assert {"token", "signup"} & set(fragment(ok))
    again = client.get("/auth/kakao/callback", params={"code": "good-code", "state": state}, follow_redirects=False)
    assert fragment(again) == {"error": "invalid_state"}
    forged = client.get("/auth/kakao/callback", params={"code": "good-code", "state": "made-up"}, follow_redirects=False)
    assert fragment(forged) == {"error": "invalid_state"}
    state, _ = start(client, "kakao")
    wrong = client.get("/auth/naver/callback", params={"code": "good-code", "state": state}, follow_redirects=False)
    assert fragment(wrong) == {"error": "invalid_state"}


def test_user_cancel_and_open_redirect(client):
    state, _ = start(client, "google", next_path="https://evil.example")
    f = fragment(client.get("/auth/google/callback", params={"code": "good-code", "state": state}, follow_redirects=False))
    assert f["next"] == "/"
    state, _ = start(client, "google")
    cancel = client.get("/auth/google/callback", params={"error": "access_denied", "state": state}, follow_redirects=False)
    assert fragment(cancel) == {"error": "access_denied"}


def test_providers_and_unconfigured(monkeypatch):
    monkeypatch.delenv("NAVER_CLIENT_ID", raising=False)
    with TestClient(app) as c:
        assert c.get("/auth/providers").json()["naver"]["configured"] is False
        assert c.get("/auth/naver/start", follow_redirects=False).status_code == 503


def test_migrations_up_down_and_legacy(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from app.db import API_DIR, Base, init_db, make_engine

    url = f"sqlite:///{tmp_path / 'm.db'}"
    init_db(url)
    tables = set(inspect(make_engine(url)).get_table_names())
    assert {"users", "health_profiles", "reviews", "oauth_states", "alembic_version"} <= tables
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.downgrade(cfg, "base")
    assert set(inspect(make_engine(url)).get_table_names()) <= {"alembic_version"}

    # 0001 시절 DB: 정보를 낸 회원은 가입 완료로, 간편로그인만 한 계정은 미완료로 옮겨진다
    command.upgrade(cfg, "0001")
    eng = make_engine(url)
    with eng.begin() as con:
        con.exec_driver_sql("INSERT INTO users (id, name, sex, created_at, updated_at) VALUES "
                            "('a', '정보 냄', 'female', '2026-12-01', '2026-12-01'), ('b', '간편만', NULL, '2026-12-01', '2026-12-01')")
    command.upgrade(cfg, "head")
    with eng.begin() as con:
        rows = dict(con.exec_driver_sql("SELECT id, terms_agreed_at IS NOT NULL FROM users").fetchall())
    assert rows == {"a": 1, "b": 0} and "signup_tickets" in inspect(make_engine(url)).get_table_names()
    command.downgrade(cfg, "base")

    legacy = f"sqlite:///{tmp_path / 'legacy.db'}"               # 예전 create_all 로 만든 DB
    Base.metadata.create_all(make_engine(legacy))
    init_db(legacy)
    assert "alembic_version" in inspect(make_engine(legacy)).get_table_names()


@pytest.mark.parametrize("name,key,value", [("kakao", "prompt", "login"), ("naver", "auth_type", "reauthenticate"),
                                            ("google", "prompt", "select_account")])
def test_reauth_after_logout(client, name, key, value):
    """로그아웃 뒤 첫 로그인: 브라우저에 남은 계정을 그냥 쓰지 않고 다시 확인하게 한다."""
    _, normal = start(client, name)
    assert key not in parse_qs(urlparse(normal).query) or name == "google" and "prompt" not in parse_qs(urlparse(normal).query)
    r = client.get(f"/auth/{name}/start", params={"next": "/", "reauth": "true"}, follow_redirects=False)
    assert parse_qs(urlparse(r.headers["location"]).query)[key] == [value]
