"""KG이니시스 웹표준결제(PC) — 테스트 결제 후 몇 분 뒤 자동 환불.

흐름 (https://manual.inicis.com/pay/stdpay_pc.html, https://manual.inicis.com/iniapi/):
  1. 웹앱 결제 화면 → POST /payments/inicis/prepare: 장바구니로 주문(결제 대기)과 결제 시도(ready)를 만들고,
     결제창 폼 값(서명 포함)을 돌려준다. 웹앱이 INIStdPay.js 로 결제창을 연다.
  2. 사용자가 카드 인증을 마치면 이니시스가 브라우저를 returnUrl(웹 /pay/return → 서버 POST /payments/inicis/return)로 보낸다
     (authToken, authUrl, idc_name ...).
  3. 서버가 authUrl 이 이니시스 승인 주소(idc_name 과 맞는 *.inicis.com)인지 확인하고 승인을 요청한다.
     금액·주문번호가 맞으면 주문 = 결제완료, 장바구니 비우기, 영양제함·배송지 저장. 승인 처리 중 문제가 생기면 망취소.
  4. 테스트용: 승인 AUTO_REFUND_MINUTES 분 뒤 서버가 INIAPI 취소(전체 환불)를 부른다 (뒤에서 도는 refund_worker).
     서버가 꺼져 있었으면 다음에 켜질 때 바로 환불한다. 주문 상태 = 환불됨.

테스트 상점 INIpayTest 는 실제 카드로 승인이 난다 (이니시스: 테스트 JS 로 결제해도 실 승인은 운영계). 그래서 환불도
운영 INIAPI 주소로 보낸다. 실제 상점으로 바꾸려면 INICIS_MID·INICIS_SIGNKEY·INICIS_INIAPI_KEY·INICIS_JS 를 바꾸고
AUTO_REFUND_MINUTES=0 으로 자동 환불을 끈다.
"""

import base64
import hashlib
import logging
import os
import socket
import threading
import time
import urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .auth import current_user
from .db import SessionLocal, get_db
from .engine import bundle, rec
from .models import CabinetItem, CartItem, Order, OrderItem, Payment, User, utcnow

log = logging.getLogger("uvicorn.error")

ENABLED = os.getenv("PAYMENTS", "inicis") == "inicis"
MID = os.getenv("INICIS_MID", "INIpayTest")
SIGNKEY = os.getenv("INICIS_SIGNKEY", "SU5JTElURV9UUklQTEVERVNfS0VZU1RS")       # INIpayTest 의 웹표준 signKey
INIAPI_KEY = os.getenv("INICIS_INIAPI_KEY", "ItEQKi3rY7uvDS8l")                 # INIpayTest 의 INIAPI key
TEST = MID == "INIpayTest"
JS_URL = os.getenv("INICIS_JS", "https://stgstdpay.inicis.com/stdjs/INIStdPay.js" if TEST
                   else "https://stdpay.inicis.com/stdjs/INIStdPay.js")
# 결제창 방식
#  - redirect(기본): 이니시스 결제 화면으로 페이지를 통째로 이동했다가 돌아온다 (이니시스 모바일웹 결제).
#    페이지 이동이라 크롬의 '로컬 네트워크 접근' 차단에 걸리지 않아 localhost·Docker 시연에서도 오류가 없다.
#  - layer: 지금 화면 위에 결제창(iframe)을 띄운다 (웹표준결제). https 실제 도메인에서만 닫기·결과 이동이 안정적이다.
PAY_VIEW = os.getenv("PAY_VIEW", "redirect")
MOBILE_URL = os.getenv("INICIS_MOBILE_URL", "https://mobile.inicis.com/smart/payment/")
HASHKEY = os.getenv("INICIS_HASHKEY", "3CB8183A4BE283555ACC8363C0360223")       # INIpayTest 의 모바일 HashKey
REFUND_URL = os.getenv("INICIS_REFUND_URL", "https://iniapi.inicis.com/api/v1/refund")
AUTO_REFUND_MINUTES = float(os.getenv("AUTO_REFUND_MINUTES", "3"))
TEST_AMOUNT = int(os.getenv("PAY_TEST_AMOUNT", "0") or 0)     # 0 이 아니면 장바구니 금액 대신 이 금액(원)으로 결제
PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
WEB_URL = os.getenv("WEB_URL", "http://localhost:3000").rstrip("/")
PENDING_MINUTES = float(os.getenv("PAY_PENDING_MINUTES", "30"))   # 결제창을 열고 이 시간 안에 승인이 없으면 주문 취소
# 인증결과의 idc_name -> 승인 요청을 보내도 되는 주소의 호스트 (이니시스 매뉴얼: authUrl 을 IDC 코드와 비교 검증)
IDC_HOSTS = {"fc": "fcstdpay.inicis.com", "ks": "ksstdpay.inicis.com", "stg": "stgstdpay.inicis.com"}
KST = ZoneInfo("Asia/Seoul")
MAX_REFUND_TRIES = 5

router = APIRouter(prefix="/payments", tags=["payments"])


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def config() -> dict:
    return {"enabled": ENABLED, "provider": "inicis", "mid": MID, "test": TEST,
            "auto_refund_minutes": AUTO_REFUND_MINUTES if AUTO_REFUND_MINUTES > 0 else None,
            "test_amount": TEST_AMOUNT or None, "view": PAY_VIEW,
            "close_js": JS_URL.replace("INIStdPay.js", "INIStdPay_close.js")}


# ---------- 1. 결제 준비 ----------
class AddressIn(BaseModel):
    recipient: str = Field(min_length=1, max_length=50)
    phone: str = Field(min_length=9, max_length=20)
    zipcode: str | None = Field(default=None, max_length=10)
    address1: str = Field(min_length=1, max_length=200)
    address2: str | None = Field(default=None, max_length=100)


class PrepareIn(BaseModel):
    address: AddressIn
    memo: str | None = Field(default=None, max_length=100)
    save_address: bool = True
    add_to_cabinet: bool = True


class PrepareOut(BaseModel):
    order_id: str
    payment_id: str
    amount: int
    js_url: str
    fields: dict[str, str]
    mode: str = "layer"            # layer: 결제창 띄우기 / redirect: action 으로 폼을 보내 페이지 이동
    action: str | None = None


def _goodname(lines: list[CartItem]) -> str:
    first = bundle.by_id[lines[0].item_id].name
    first = first if len(first) <= 30 else first[:29] + "…"
    return first + (f" 외 {len(lines) - 1}건" if len(lines) > 1 else "")


@router.post("/inicis/prepare", response_model=PrepareOut)
def prepare(body: PrepareIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not ENABLED:
        raise HTTPException(404, "결제가 꺼져 있어요 (PAYMENTS)")
    cart = [c for c in user.cart if c.item_id in bundle.by_id]
    if not cart:
        raise HTTPException(400, "장바구니가 비어 있습니다")
    prices = {c.item_id: rec.item_out(bundle.by_id[c.item_id]).price for c in cart}
    if any(p is None for p in prices.values()):
        raise HTTPException(409, "가격이 아직 없는 상품이 있어요. 잠시 뒤 다시 시도해 주세요")
    amount = TEST_AMOUNT or sum(prices[c.item_id] * c.qty for c in cart)
    a = body.address
    order = Order(user_id=user.id, status="pending", recipient=a.recipient.strip(), phone=a.phone.strip(),
                  zipcode=a.zipcode, address1=a.address1.strip(), address2=(a.address2 or "").strip() or None,
                  memo=(body.memo or "").strip() or None)
    order.items = [OrderItem(item_id=c.item_id, qty=c.qty, unit_price=prices[c.item_id]) for c in cart]
    db.add(order)
    db.flush()
    ts = str(int(time.time() * 1000))
    oid = f"ONI{datetime.now(KST):%Y%m%d%H%M%S}{order.id[:8]}"
    pay = Payment(order_id=order.id, user_id=user.id, provider="inicis", mid=MID, oid=oid, amount=amount,
                  status="ready", raw={"options": {"save_address": body.save_address,
                                                   "add_to_cabinet": body.add_to_cabinet}})
    db.add(pay)
    db.commit()
    if PAY_VIEW == "redirect":
        return PrepareOut(order_id=order.id, payment_id=pay.id, amount=amount, js_url="", mode="redirect",
                          action=MOBILE_URL, fields=_mobile_fields(pay, amount, _goodname(cart), a, user))
    fields = {
        "version": "1.0", "gopaymethod": "Card", "mid": MID, "oid": oid, "price": str(amount), "timestamp": ts,
        "use_chkfake": "Y",
        "signature": sha256(f"oid={oid}&price={amount}&timestamp={ts}"),
        "verification": sha256(f"oid={oid}&price={amount}&signKey={SIGNKEY}&timestamp={ts}"),
        "mKey": sha256(SIGNKEY),
        "currency": "WON", "goodname": _goodname(cart), "buyername": a.recipient.strip()[:30],
        "buyertel": a.phone.strip(), "buyeremail": user.email or "",
        # 이니시스는 returnUrl·closeUrl 이 결제를 요청한 화면과 같은 도메인이길 요구한다(V023).
        # 그래서 웹(/pay/return)으로 받고, 웹이 그 값을 그대로 이 서버의 /payments/inicis/return 으로 넘긴다.
        "returnUrl": f"{WEB_URL}/pay/return",
        # 결제창 닫기 주소는 결제창을 연 화면(웹)과 도메인이 같아야 한다 (다르면 이니시스가 V023 으로 거절)
        "closeUrl": f"{WEB_URL}/pay/close",
        "acceptmethod": "HPP(1):below1000:centerCd(Y)",
        "merchantData": pay.id, "charset": "UTF-8",
    }
    return PrepareOut(order_id=order.id, payment_id=pay.id, amount=amount, js_url=JS_URL, fields=fields)


def _mobile_fields(pay: Payment, amount: int, goods: str, a: AddressIn, user: User) -> dict[str, str]:
    """이니시스 모바일웹 결제 요청 값. 결과는 P_NEXT_URL(웹 /pay/return)로 페이지째 돌아온다."""
    ts = str(int(time.time() * 1000))
    f = {
        "P_INI_PAYMENT": "CARD", "P_MID": MID, "P_OID": pay.oid, "P_AMT": str(amount), "P_GOODS": goods,
        "P_UNAME": a.recipient.strip()[:30], "P_MOBILE": a.phone.strip(), "P_EMAIL": user.email or "",
        "P_NEXT_URL": f"{WEB_URL}/pay/return", "P_NOTI": pay.id, "P_CHARSET": "utf8",
        "P_RESERVED": "below1000=Y&centerCd=Y&twotrs_isp=Y&block_isp=Y&apprun_check=Y",
    }
    if HASHKEY:                                    # 금액 위변조 확인 (amt_hash)
        f["P_RESERVED"] += "&amt_hash=Y"
        f["P_TIMESTAMP"] = ts
        f["P_CHKFAKE"] = base64.b64encode(
            hashlib.sha512(f"{amount}{pay.oid}{ts}{HASHKEY}".encode()).digest()).decode()
    return f


def _mobile_trusted(url: str) -> bool:
    u = urllib.parse.urlparse(url or "")
    return u.scheme == "https" and bool(u.hostname) and u.hostname.endswith("mobile.inicis.com")


def _mobile_return(form: dict) -> RedirectResponse:
    """모바일웹 결제 결과: P_STATUS=00 이면 P_REQ_URL 로 승인 요청."""
    with SessionLocal() as db:
        pay = db.scalar(select(Payment).where(Payment.id == form.get("P_NOTI", "")))
        if not pay or pay.status != "ready":
            return _back("/checkout", payfail="결제 정보를 찾지 못했어요")
        order = db.get(Order, pay.order_id)
        if form.get("P_STATUS") != "00":
            msg = (form.get("P_RMESG1") or "결제를 취소했어요")[:300]
            pay.status, pay.error = "failed", msg
            if order and order.status == "pending":
                order.status, order.cancelled_at = "cancelled", utcnow()
            db.commit()
            return _back("/checkout", payfail=msg)
        req_url, tid = form.get("P_REQ_URL", ""), form.get("P_TID", "")
        if not _mobile_trusted(req_url) or not tid:
            pay.status, pay.error = "failed", "승인 주소를 확인하지 못했어요 (P_REQ_URL)"
            db.commit()
            return _back("/checkout", payfail=pay.error)
        try:
            res = httpx.post(req_url, data={"P_MID": MID, "P_TID": tid}, timeout=20)
            r = {k: v[0] for k, v in urllib.parse.parse_qs(res.content.decode("utf-8", "replace"),
                                                           keep_blank_values=True).items()}
        except httpx.HTTPError as e:
            pay.status, pay.error = "failed", f"승인 요청 실패: {e}"[:300]
            db.commit()
            return _back("/checkout", payfail="승인 요청에 실패했어요. 카드사 승인이 났다면 자동으로 취소돼요")
        ok = r.get("P_STATUS") == "00" and r.get("P_OID") == pay.oid and str(r.get("P_AMT")) == str(pay.amount)
        approved = {"tid": r.get("P_TID") or tid, "payMethod": r.get("P_TYPE"), "CARD_Num": r.get("P_CARD_NUM"),
                    "applNum": r.get("P_AUTH_NO"), "P_FN_NM": r.get("P_FN_NM"), "mobile": r}
        if not ok:
            pay.raw = {**(pay.raw or {}), "approve": r}
            if r.get("P_STATUS") == "00":           # 승인은 났는데 주문번호·금액이 다름 → 바로 취소
                pay.status, pay.tid = "approved", approved["tid"]
                refund(db, pay, "결제 금액 불일치 취소")
            pay.status, pay.error = "failed", (r.get("P_RMESG1") or "승인 실패")[:300]
            db.commit()
            return _back("/checkout", payfail=pay.error)
        try:
            _approved(db, pay, order, approved)
            db.commit()
        except Exception as e:
            db.rollback()
            log.exception("결제 승인 후 처리 실패")
            pay = db.get(Payment, pay.id)
            pay.status, pay.tid = "approved", approved["tid"]
            refund(db, pay, "주문 저장 실패 취소")
            return _back("/checkout", payfail=f"주문 저장에 실패해 결제를 취소했어요 ({e})")
        return _back(f"/orders/{order.id}", paid="1")


@router.get("/inicis/close", response_class=HTMLResponse, include_in_schema=False)
def close_page():
    """결제창의 닫기(X)를 누르면 이니시스가 이 주소를 열고, 이 스크립트가 결제창을 닫는다."""
    js = JS_URL.replace("INIStdPay.js", "INIStdPay_close.js")
    return f'<!doctype html><meta charset="utf-8"><script src="{js}" charset="UTF-8"></script>'


# ---------- 2·3. 인증 결과 → 승인 ----------
def _trusted(url: str, idc: str) -> bool:
    u = urllib.parse.urlparse(url or "")
    return u.scheme == "https" and IDC_HOSTS.get(idc) == u.hostname


def _auth_params(token: str, amount: int) -> dict:
    ts = str(int(time.time() * 1000))
    return {"mid": MID, "authToken": token, "timestamp": ts,
            "signature": sha256(f"authToken={token}&timestamp={ts}"),
            "verification": sha256(f"authToken={token}&signKey={SIGNKEY}&timestamp={ts}"),
            "charset": "UTF-8", "format": "JSON", "price": str(amount)}


def _net_cancel(url: str, idc: str, token: str, amount: int) -> None:
    """승인은 났는데 우리 쪽 처리가 실패했을 때 그 승인을 되돌린다 (인증 결과 후 10분 안에만)."""
    if not _trusted(url, idc):
        return
    try:
        httpx.post(url, data=_auth_params(token, amount), timeout=15)
    except httpx.HTTPError as e:
        log.error("이니시스 망취소 실패: %s", e)


def _back(path: str, **q) -> RedirectResponse:
    return RedirectResponse(f"{WEB_URL}{path}" + (f"?{urllib.parse.urlencode(q)}" if q else ""), status_code=303)


@router.post("/inicis/return", include_in_schema=False)
async def inicis_return(request: Request):
    """이니시스가 브라우저를 보내는 곳 (form POST). 승인 후 웹앱 주문 화면으로 보낸다."""
    raw = await request.body()
    form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace"),
                                                       keep_blank_values=True).items()}
    if "P_STATUS" in form:                                     # 모바일웹(페이지 이동) 결제 결과
        return _mobile_return(form)
    with SessionLocal() as db:
        pay = db.scalar(select(Payment).where(Payment.oid == form.get("orderNumber", "")))
        if not pay or pay.status != "ready":
            return _back("/checkout", payfail="결제 정보를 찾지 못했어요")
        order = db.get(Order, pay.order_id)
        if form.get("resultCode") != "0000":
            pay.status, pay.error = "failed", (form.get("resultMsg") or "결제가 취소되었어요")[:300]
            db.commit()
            return _back("/checkout", payfail=pay.error)
        token, idc = form.get("authToken", ""), form.get("idc_name", "")
        auth_url, net_url = form.get("authUrl", ""), form.get("netCancelUrl", "")
        if form.get("mid") != MID or not _trusted(auth_url, idc):
            pay.status, pay.error = "failed", "승인 주소를 확인하지 못했어요 (authUrl/idc_name)"
            db.commit()
            return _back("/checkout", payfail=pay.error)
        try:
            r = httpx.post(auth_url, data=_auth_params(token, pay.amount), timeout=20).json()
        except (httpx.HTTPError, ValueError) as e:
            _net_cancel(net_url, idc, token, pay.amount)
            pay.status, pay.error = "failed", f"승인 요청 실패: {e}"[:300]
            db.commit()
            return _back("/checkout", payfail="승인 요청에 실패했어요. 결제는 취소됐어요")
        ok = (r.get("resultCode") == "0000" and str(r.get("TotPrice")) == str(pay.amount)
              and r.get("MOID") == pay.oid)
        if not ok:
            if r.get("resultCode") == "0000":                 # 승인은 났는데 금액·주문번호가 다름 → 되돌림
                _net_cancel(net_url, idc, token, pay.amount)
            pay.status, pay.error = "failed", (r.get("resultMsg") or "승인 실패")[:300]
            pay.raw = {**(pay.raw or {}), "approve": r}
            db.commit()
            return _back("/checkout", payfail=pay.error)
        try:
            _approved(db, pay, order, r)
            db.commit()
        except Exception as e:                                # 우리 DB 처리 실패 → 승인 되돌림
            db.rollback()
            _net_cancel(net_url, idc, token, pay.amount)
            log.exception("결제 승인 후 처리 실패")
            return _back("/checkout", payfail=f"주문 저장에 실패해 결제를 취소했어요 ({e})")
        return _back(f"/orders/{order.id}", paid="1")


def _approved(db: Session, pay: Payment, order: Order, r: dict) -> None:
    now = utcnow()
    opts = (pay.raw or {}).get("options", {})
    pay.status, pay.tid, pay.approved_at = "approved", r.get("tid"), now
    pay.pay_method = r.get("payMethod")
    pay.card_num, pay.appl_num = r.get("CARD_Num"), r.get("applNum")
    pay.card_name = r.get("P_FN_NM") or r.get("CARD_BankCode") or r.get("CARD_Code")
    pay.refund_due_at = now + timedelta(minutes=AUTO_REFUND_MINUTES) if AUTO_REFUND_MINUTES > 0 else None
    pay.raw = {**(pay.raw or {}), "approve": r}
    order.status = "paid"
    user = db.get(User, order.user_id)
    bought = {i.item_id for i in order.items}
    db.execute(delete(CartItem).where(CartItem.user_id == user.id, CartItem.item_id.in_(bought)))
    if opts.get("add_to_cabinet"):
        have = {c.item_id for c in user.cabinet}
        db.add_all(CabinetItem(user_id=user.id, item_id=i, source="order") for i in bought if i not in have)
    if opts.get("save_address"):
        from .me import AddressIn as MeAddress, save_address
        save_address(db, user, MeAddress(recipient=order.recipient, phone=order.phone, zipcode=order.zipcode,
                                         address1=order.address1, address2=order.address2))


# ---------- 4. 환불 (INIAPI 취소) ----------
def _client_ip() -> str:
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def refund(db: Session, pay: Payment, reason: str = "테스트 결제 자동 환불") -> bool:
    """승인된 결제 전체 취소. 성공(또는 이미 취소됨)이면 True."""
    if pay.status != "approved" or not pay.tid:
        return pay.status == "refunded"
    ts = datetime.now(KST).strftime("%Y%m%d%H%M%S")
    ip = _client_ip()
    data = {"type": "Refund", "paymethod": "Card", "timestamp": ts, "clientIp": ip, "mid": pay.mid,
            "tid": pay.tid, "msg": reason[:80],
            "hashData": hashlib.sha512(f"{INIAPI_KEY}Refund" f"Card{ts}{ip}{pay.mid}{pay.tid}".encode()).hexdigest()}
    tries = int((pay.raw or {}).get("refund_tries", 0)) + 1
    try:
        r = httpx.post(REFUND_URL, data=data, timeout=20).json()
    except (httpx.HTTPError, ValueError) as e:
        r = {"resultCode": "XX", "resultMsg": str(e)}
    done = r.get("resultCode") == "00" or "기 취소" in (r.get("resultMsg") or "")
    pay.raw = {**(pay.raw or {}), "refund": r, "refund_tries": tries}
    order = db.get(Order, pay.order_id)
    if done:
        pay.status, pay.refunded_at, pay.error = "refunded", utcnow(), None
        if order and order.status in ("paid", "shipping", "delivered", "pending"):
            order.status, order.cancelled_at = "refunded", utcnow()
    else:
        pay.error = f"환불 실패({r.get('resultCode')}): {r.get('resultMsg')}"[:300]
        if tries >= MAX_REFUND_TRIES:
            pay.status = "refund_failed"
        else:                                                 # 2분 뒤 다시
            pay.refund_due_at = utcnow() + timedelta(minutes=2)
        log.error("이니시스 환불 실패 (%s번째): %s", tries, pay.error)
    db.commit()
    return done


@router.post("/{payment_id}/refund")
def refund_now(payment_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """(테스트) 지금 바로 환불."""
    pay = db.get(Payment, payment_id)
    if not pay or pay.user_id != user.id:
        raise HTTPException(404, "결제를 찾을 수 없습니다")
    if not refund(db, pay, "사용자 요청 환불"):
        raise HTTPException(502, pay.error or "환불하지 못했어요")
    return {"status": pay.status}


def _due(db: Session) -> list[Payment]:
    return list(db.scalars(select(Payment).where(Payment.status == "approved", Payment.refund_due_at.is_not(None),
                                                 Payment.refund_due_at <= utcnow())))


def expire_pending(db: Session, minutes: float | None = None) -> int:
    """결제창을 닫았거나 결제하지 않고 떠난 주문(결제 대기)을 minutes 분 뒤 취소한다. 취소한 개수를 돌려준다."""
    from datetime import timedelta
    cut = utcnow() - timedelta(minutes=PENDING_MINUTES if minutes is None else minutes)
    n = 0
    for order in db.scalars(select(Order).where(Order.status == "pending", Order.created_at <= cut)).all():
        order.status, order.cancelled_at = "cancelled", utcnow()
        for pay in order.payments:
            if pay.status == "ready":
                pay.status, pay.error = "failed", "결제창을 닫았거나 시간이 지나 취소됐어요"
        n += 1
    if n:
        db.commit()
    return n


def refund_worker(stop: threading.Event, every: float = 15.0) -> None:
    """뒤에서 돌며 (1) 환불 시각이 된 테스트 결제를 환불하고 (2) 오래된 결제 대기 주문을 취소한다. 서버가 켜질 때 밀린 것부터."""
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                if AUTO_REFUND_MINUTES > 0:
                    for pay in _due(db):
                        if refund(db, pay):
                            log.warning("테스트 결제 자동 환불: 주문 %s, %s원", pay.order_id, f"{pay.amount:,}")
                if expire_pending(db):
                    log.info("결제 대기 주문 정리함")
        except Exception:
            log.exception("자동 환불·결제 대기 정리 중 오류")
        stop.wait(every)


def start_refund_worker() -> threading.Event | None:
    if not ENABLED:
        return None
    stop = threading.Event()
    threading.Thread(target=refund_worker, args=(stop,), name="auto-refund", daemon=True).start()
    return stop
