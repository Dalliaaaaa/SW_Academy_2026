"""상품 단위 구매 확정, 필터·정렬·필터 목록, 랭킹 필터, 리뷰 요약, 도우미의 '방금 본 상품', 결제 대기 정리."""

from fastapi.testclient import TestClient

from app.engine import bundle
from app.main import app

ADDR = {"recipient": "김테스트", "phone": "010-1234-5678", "zipcode": "06236", "address1": "서울 강남구 테헤란로 1"}


def _login(client, email):
    import uuid
    r = client.post("/auth/signup", json={"email": email, "password": "password123", "agree_terms": True, "name": "테스터",
                                         "nickname": "n" + uuid.uuid4().hex[:8], "sex": "female", "birth_date": "1994-05-12"})
    if r.status_code >= 400:
        r = client.post("/auth/email/login", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_item_confirm_and_review():
    with TestClient(app) as client:
        h = _login(client, "confirm@test.dev")
        ids = [it.id for it in bundle.items[:3]]
        for i in ids:
            client.put(f"/me/cart/{i}", headers=h, json={"qty": 1})
        o = client.post("/me/orders", headers=h, json={"address": ADDR}).json()
        assert all(l["can_confirm"] for l in o["lines"])
        r = client.post(f"/me/orders/{o['id']}/items/{ids[0]}/confirm", headers=h).json()
        assert r["status"] == "shipping"
        first = next(l for l in r["lines"] if l["item_id"] == ids[0])
        assert first["confirmed_at"] and not first["can_confirm"]
        assert client.get(f"/items/{ids[0]}/review-status", headers=h).json()["can_write"]
        assert not client.get(f"/items/{ids[1]}/review-status", headers=h).json()["can_write"]
        assert client.post(f"/me/orders/{o['id']}/items/{ids[0]}/confirm", headers=h).status_code == 409
        for i in ids[1:]:
            r = client.post(f"/me/orders/{o['id']}/items/{i}/confirm", headers=h).json()
        assert r["status"] == "delivered"


def test_filters_sort_and_facets():
    with TestClient(app) as client:
        f = client.get("/items/facets").json()
        assert f["ingredients"] and all(x["count"] > 0 for x in f["ingredients"])
        for x in f["ingredients"][:5]:
            got = client.get("/items", params={"ingredient": x["id"], "limit": 500}).json()
            assert len(got) == x["count"]
        rev = client.get("/items", params={"sort": "reviews", "limit": 50}).json()
        counts = [i["review_count"] for i in rev]
        assert counts == sorted(counts, reverse=True)
        top = f["ingredients"][0]["id"]
        rk = client.get("/ranking", params={"ingredient": top, "limit": 5}).json()
        assert rk and all(top for r in rk)


def test_chat_recent_compare():
    with TestClient(app) as client:
        a, b = bundle.items[0].id, bundle.items[5].id
        r = client.post("/agent/chat", json={"message": "방금 전 상품이랑 지금 상품이랑 뭐가 달라?", "viewing": b,
                                             "recent": [b, a]}).json()
        ids = [x["item"]["id"] for x in r["items"]]
        assert set(ids[:2]) == {a, b}, r["reply"]


def test_chat_prev_beats_old_conversation():
    """상세 화면: 앞 대화에서 다른 상품을 보여 줬어도 '방금 전 거랑 차이'는 방금 본 상품 ↔ 지금 상품."""
    with TestClient(app) as client:
        a, b, x, y = (bundle.items[i].id for i in (0, 5, 8, 9))
        history = [{"role": "me", "text": "피곤해", "items": [], "goals": []},
                   {"role": "bot", "text": "골랐어요", "items": [x, y], "goals": ["energy"]}]
        r = client.post("/agent/chat", json={"message": "방금 전 거랑 차이가 뭐야?", "viewing": b,
                                             "recent": [a, x], "history": history}).json()
        ids = [i["item"]["id"] for i in r["items"]]
        assert ids[:2] == [a, b], r["reply"]
        assert "지금 보는" in r["reply"] and "방금 본" in r["reply"]


def test_expire_pending():
    from datetime import timedelta
    from app.db import SessionLocal
    from app.models import Order, User
    from app import payments
    with TestClient(app) as client:
        _login(client, "pending@test.dev")
        with SessionLocal() as db:
            u = db.query(User).filter(User.email == "pending@test.dev").one()
            o = Order(user_id=u.id, status="pending", created_at=payments.utcnow() - timedelta(minutes=45))
            db.add(o)
            db.commit()
            assert payments.expire_pending(db) >= 1
            db.refresh(o)
            assert o.status == "cancelled"
