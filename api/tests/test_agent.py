"""AI 도우미: 이전 대화를 받아 '아까 그거', '첫 번째랑 두 번째', '다른 거 더'를 알아듣는다."""

from fastapi.testclient import TestClient

from app.main import app


def test_follow_up_questions_use_history():
    with TestClient(app) as c:
        prof = {"taking": ["D0006"]}
        r1 = c.post("/agent/chat", json={"profile": prof, "message": "뼈가 약해진 것 같아"}).json()
        ids = [r["item"]["id"] for r in r1["items"]]
        assert len(ids) >= 2 and r1["goals"] == ["bone"]
        hist = [{"role": "me", "text": "뼈가 약해진 것 같아"},
                {"role": "bot", "text": r1["reply"], "items": ids, "goals": r1["goals"]}]
        cmp_ = c.post("/agent/chat", json={"profile": prof, "message": "아까 첫 번째랑 두 번째 거 뭔 차이가 있어?",
                                          "history": hist}).json()
        assert [r["item"]["id"] for r in cmp_["items"]] == ids[:2] and "비교" in cmp_["reply"]
        one = c.post("/agent/chat", json={"profile": prof, "message": "두 번째 거 같이 먹어도 돼?", "history": hist}).json()
        assert ids[1] in one["reply"] or c.get(f"/items/{ids[1]}").json()["item"]["name"] in one["reply"]
        more = c.post("/agent/chat", json={"profile": prof, "message": "다른 거 더 보여줘", "history": hist}).json()
        assert more["items"] and not set(r["item"]["id"] for r in more["items"]) & set(ids)
        ask = c.post("/agent/chat", json={"profile": prof, "message": "차이가 뭐야?"}).json()
        assert ask["items"] == [] and "어떤 두 상품" in ask["reply"]


def test_understand_everyday_sentences():
    from app.agent import understand
    assert understand("출근하면 너무 피곤하고 손톱이 잘 부러져") == (["energy"], ["biotin"])
    assert understand("잠이안와요")[0] == ["sleep"]
    assert understand("장바구니에 담아줘")[0] == []                  # '장'(장 건강)으로 읽지 않는다
    assert understand("요즘 술자리가 많아서 간이 걱정")[0] == ["liver"]
    assert understand("눈이 뻑뻑하고 잠도 못 자")[0] == ["eye", "sleep"]


def test_compare_has_a_table_and_actions_put_items_in_place():
    import uuid
    with TestClient(app) as c:
        r1 = c.post("/agent/chat", json={"message": "뼈가 약해진 것 같아"}).json()
        ids = [r["item"]["id"] for r in r1["items"]]
        hist = [{"role": "bot", "text": r1["reply"], "items": ids, "goals": r1["goals"]}]
        cmp_ = c.post("/agent/chat", json={"message": "첫 번째랑 두 번째 비교해줘", "history": hist}).json()
        t = cmp_["table"]
        assert t["columns"][1].startswith("1.") and [row[0] for row in t["rows"]][:3] == ["브랜드", "주성분", "제형"]

        guest = c.post("/agent/chat", json={"message": "1번 영양제함에 추가해", "history": hist}).json()
        assert "로그인" in guest["reply"] and not guest.get("actions")
        tok = c.post("/auth/signup", json={"email": f"{uuid.uuid4().hex[:8]}@example.com", "password": "password123",
                                           "agree_terms": True, "name": "도우미", "nickname": "a" + uuid.uuid4().hex[:8],
                                           "sex": None, "birth_date": None}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        r = c.post("/agent/chat", json={"message": "1번 영양제함에 추가해", "history": hist}, headers=h).json()
        assert r["actions"] == [{"target": "cabinet", "items": [ids[0]]}] and "영양제함에 넣었어요" in r["reply"]
        assert [x["item"]["id"] for x in c.get("/me/cabinet", headers=h).json()] == [ids[0]]
        r = c.post("/agent/chat", json={"message": "전부 장바구니에 담아줘", "history": hist}, headers=h).json()
        assert sorted(x["item"]["id"] for x in c.get("/me/cart", headers=h).json()) == sorted(ids)
        r = c.post("/agent/chat", json={"message": "2번 찜해줘", "history": hist}, headers=h).json()
        assert [x["id"] for x in c.get("/me/wishlist", headers=h).json()] == [ids[1]]


def test_review_question_without_reviews_says_so():
    with TestClient(app) as c:
        r = c.post("/agent/chat", json={"message": "이거 먹은 사람들 후기 어때?", "viewing": "D0001"}).json()
        assert "리뷰" in r["reply"] and r["items"][0]["item"]["id"] == "D0001"
