"""KG이니시스 테스트 결제 (app/payments.py) — 이니시스 응답은 흉내 낸다 (실제 결제·환불은 하지 않음)."""

import hashlib
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app import payments
from app.db import SessionLocal
from app.engine import bundle, images
from app.main import app
from app.models import Order, Payment, utcnow


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(images, "prices", {it.id: 10.0 for it in bundle.items})    # 데모 번들에는 가격이 없다
    monkeypatch.setattr(payments, "PAY_VIEW", "layer")         # 아래 테스트는 웹표준(레이어) 결제창 기준
    with TestClient(app) as c:
        yield c


def member(c):
    r = c.post("/auth/signup", json={"email": f"{uuid.uuid4().hex[:8]}@example.com", "password": "password123",
                                     "agree_terms": True, "name": "결제", "nickname": "p" + uuid.uuid4().hex[:8],
                                     "sex": None, "birth_date": None})
    return {"Authorization": f"Bearer {r.json()['token']}"}


ADDR = {"recipient": "김지은", "phone": "010-1234-5678", "zipcode": "04524", "address1": "서울 중구 세종대로 110"}


def prepare(c, h, item="D0001", qty=2):
    assert c.put(f"/me/cart/{item}", json={"qty": qty}, headers=h).status_code == 200
    r = c.post("/payments/inicis/prepare", json={"address": ADDR, "save_address": True, "add_to_cabinet": True},
               headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_prepare_signs_the_request_like_the_manual(client):
    h = member(client)
    p = prepare(client, h)
    f = p["fields"]
    assert p["amount"] == 2 * 14000 and f["price"] == "28000" and f["mid"] == "INIpayTest"
    sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
    assert f["signature"] == sha(f"oid={f['oid']}&price=28000&timestamp={f['timestamp']}")
    assert f["verification"] == sha(f"oid={f['oid']}&price=28000&signKey={payments.SIGNKEY}&timestamp={f['timestamp']}")
    assert f["mKey"] == sha(payments.SIGNKEY) and "centerCd(Y)" in f["acceptmethod"]
    assert f["returnUrl"].endswith("/pay/return") and f["closeUrl"].endswith("/pay/close") and p["js_url"].startswith("https://stgstdpay.inicis.com")
    # 결제 대기 주문은 주문 내역에 안 보이고, 장바구니도 그대로
    assert client.get("/me/orders", headers=h).json() == []
    assert len(client.get("/me/cart", headers=h).json()) == 1


def auth_result(oid, **kw):
    return {"resultCode": "0000", "resultMsg": "성공", "mid": "INIpayTest", "orderNumber": oid,
            "authToken": "tok+en/abc==", "idc_name": "stg", "authUrl": "https://stgstdpay.inicis.com/api/payAuth",
            "netCancelUrl": "https://stgstdpay.inicis.com/api/netCancel", "charset": "UTF-8", **kw}


def post_return(c, form):
    return c.post("/payments/inicis/return", content=urlencode(form),
                  headers={"Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False)


def test_approve_then_auto_refund(client, monkeypatch):
    h = member(client)
    p = prepare(client, h)
    oid, amount = p["fields"]["oid"], p["amount"]
    calls = []

    def fake_post(url, data=None, timeout=None):
        calls.append((url, data))
        if url.endswith("/payAuth"):
            sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
            assert data["authToken"] == "tok+en/abc=="           # '+' 가 사라지지 않게 POST 로
            assert data["signature"] == sha(f"authToken={data['authToken']}&timestamp={data['timestamp']}")
            return FakeResponse({"resultCode": "0000", "resultMsg": "정상처리", "tid": "StdpayCARDINIpayTest0001",
                                 "MOID": oid, "TotPrice": str(amount), "payMethod": "Card", "applNum": "12345678",
                                 "CARD_Num": "53627600****4567"})
        if url == payments.REFUND_URL:
            expect = hashlib.sha512((payments.INIAPI_KEY + "Refund" + "Card" + data["timestamp"] + data["clientIp"]
                                     + "INIpayTest" + "StdpayCARDINIpayTest0001").encode()).hexdigest()
            assert data["hashData"] == expect and data["type"] == "Refund" and data["paymethod"] == "Card"
            return FakeResponse({"resultCode": "00", "resultMsg": "정상처리되었습니다."})
        raise AssertionError(url)

    monkeypatch.setattr(httpx, "post", fake_post)
    r = post_return(client, auth_result(oid))
    assert r.status_code == 303 and urlparse(r.headers["location"]).path == f"/orders/{p['order_id']}"
    o = client.get(f"/me/orders/{p['order_id']}", headers=h).json()
    assert o["status"] == "paid" and o["total"] == amount and o["payment"]["status"] == "approved"
    assert o["payment"]["card_num"] == "53627600****4567" and o["payment"]["refund_due_at"]
    assert client.get("/me/cart", headers=h).json() == []                       # 산 상품은 장바구니에서 빠짐
    assert "D0001" in [c["item"]["id"] for c in client.get("/me/cabinet", headers=h).json()]

    with SessionLocal() as db:                                                # 환불 시각이 지났다고 치고 한 바퀴
        pay = db.get(Payment, p["payment_id"])
        pay.refund_due_at = utcnow() - timedelta(seconds=1)
        db.commit()
        assert [x.id for x in payments._due(db)] == [p["payment_id"]]
        assert payments.refund(db, payments._due(db)[0])
    o = client.get(f"/me/orders/{p['order_id']}", headers=h).json()
    assert o["status"] == "refunded" and o["payment"]["status"] == "refunded" and o["payment"]["refunded_at"]
    assert [u for u, _ in calls] == ["https://stgstdpay.inicis.com/api/payAuth", payments.REFUND_URL]


def test_forged_auth_url_or_failure_is_not_approved(client, monkeypatch):
    h = member(client)
    p = prepare(client, h)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not call")))
    r = post_return(client, auth_result(p["fields"]["oid"], authUrl="https://evil.example.com/api/payAuth"))
    assert r.status_code == 303 and "payfail" in parse_qs(urlparse(r.headers["location"]).query)
    with SessionLocal() as db:
        assert db.get(Payment, p["payment_id"]).status == "failed"
        assert db.get(Order, p["order_id"]).status == "pending"

    p2 = prepare(client, h)
    r = post_return(client, auth_result(p2["fields"]["oid"], resultCode="V013", resultMsg="사용자 취소"))
    assert "사용자 취소" in parse_qs(urlparse(r.headers["location"]).query)["payfail"][0]


def test_amount_mismatch_is_net_cancelled(client, monkeypatch):
    h = member(client)
    p = prepare(client, h)
    urls = []

    def fake_post(url, data=None, timeout=None):
        urls.append(url)
        if url.endswith("/payAuth"):
            return FakeResponse({"resultCode": "0000", "MOID": p["fields"]["oid"], "TotPrice": "1", "tid": "T"})
        return FakeResponse({"resultCode": "0000"})

    monkeypatch.setattr(httpx, "post", fake_post)
    post_return(client, auth_result(p["fields"]["oid"]))
    assert urls == ["https://stgstdpay.inicis.com/api/payAuth", "https://stgstdpay.inicis.com/api/netCancel"]
    with SessionLocal() as db:
        assert db.get(Payment, p["payment_id"]).status == "failed"


# ---------- 페이지 이동(모바일웹) 결제: localhost·Docker 시연 기본 ----------
class FakeText:
    def __init__(self, text):
        self.content = text.encode("utf-8")


def test_redirect_mode_prepare_and_approve(client, monkeypatch):
    monkeypatch.setattr(payments, "PAY_VIEW", "redirect")
    h = member(client)
    p = prepare(client, h)
    f = p["fields"]
    assert p["mode"] == "redirect" and p["action"].startswith("https://mobile.inicis.com")
    assert f["P_NEXT_URL"].endswith("/pay/return") and f["P_AMT"] == str(p["amount"])
    import base64
    want = base64.b64encode(hashlib.sha512(f"{f['P_AMT']}{f['P_OID']}{f['P_TIMESTAMP']}{payments.HASHKEY}".encode()).digest()).decode()
    assert f["P_CHKFAKE"] == want and "amt_hash=Y" in f["P_RESERVED"]

    def fake_post(url, data=None, timeout=None):
        assert url == "https://ksmobile.inicis.com/smart/pay_req_url.php" and data["P_TID"] == "T123"
        return FakeText(urlencode({"P_STATUS": "00", "P_TID": "T123", "P_OID": f["P_OID"], "P_AMT": f["P_AMT"],
                                   "P_TYPE": "CARD", "P_AUTH_NO": "30001234", "P_CARD_NUM": "1234-****", "P_FN_NM": "신한"}))
    monkeypatch.setattr(payments.httpx, "post", fake_post)
    r = post_return(client, {"P_STATUS": "00", "P_TID": "T123", "P_NOTI": p["payment_id"],
                             "P_REQ_URL": "https://ksmobile.inicis.com/smart/pay_req_url.php", "P_RMESG1": "성공"})
    assert r.status_code == 303 and "/orders/" in r.headers["location"] and "paid=1" in r.headers["location"]
    o = client.get(f"/me/orders/{p['order_id']}", headers=h).json()
    assert o["status"] == "paid" and o["payment"]["status"] == "approved"


def test_redirect_mode_cancel_and_forged_url(client, monkeypatch):
    monkeypatch.setattr(payments, "PAY_VIEW", "redirect")
    monkeypatch.setattr(payments.httpx, "post", lambda *a, **k: pytest.fail("승인 요청을 보내면 안 된다"))
    h = member(client)
    p = prepare(client, h)
    r = post_return(client, {"P_STATUS": "01", "P_NOTI": p["payment_id"], "P_RMESG1": "사용자 취소"})
    assert r.status_code == 303 and "payfail=" in r.headers["location"]
    p2 = prepare(client, h)
    r = post_return(client, {"P_STATUS": "00", "P_TID": "T9", "P_NOTI": p2["payment_id"],
                             "P_REQ_URL": "https://evil.example.com/approve"})
    assert "payfail=" in r.headers["location"]
