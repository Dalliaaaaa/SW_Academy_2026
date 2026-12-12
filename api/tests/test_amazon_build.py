"""아마존 리뷰 DB 만들기(app/amazon_build.py)와 읽기(app/reviews.py), 개발용 데이터 보기(/admin) — 데모 번들로."""

import json

from fastapi.testclient import TestClient

from app import config
from app.amazon_build import build, built_for, split_title
from app.engine import bundle
from app.main import app
from app.reviews import DatasetReviews


def test_build_and_read(tmp_path):
    items = [it.id for it in bundle.items]
    users = list(bundle.user_row)
    rows = [{"user_id": users[0], "item_id": items[0], "review": "Love it\nSmall softgels, easy.", "timestamp": 1600000000, "rating": 5.0},
            {"user_id": users[0], "item_id": items[1], "review": "fine", "timestamp": 1600000100, "rating": 4.0},
            {"user_id": users[0], "item_id": items[2], "review": "Too big to swallow for me honestly", "timestamp": 1600000200, "rating": 2.0},
            {"user_id": "someone", "item_id": items[0], "review": "bad", "timestamp": 1500000000, "rating": 1.0},
            {"user_id": "someone", "item_id": "NOT_IN_BUNDLE", "review": "x", "timestamp": 1500000000, "rating": 3.0}]
    src = tmp_path / "interactions.jsonl"
    src.write_text("".join(json.dumps(r) + "\n" for r in rows) + "{broken\n", encoding="utf-8")
    out = tmp_path / "amazon"
    info = build([src], config.BUNDLE_DIR, out, users=1)
    assert info["counts"] == {"lines": 6, "kept": 4, "other_items": 1, "bad": 1, "model_user_reviews": 3}
    assert built_for(out) == bundle.manifest["modelVersion"]

    revs = DatasetReviews(out, bundle)
    assert revs.demo_users[0]["model_user_id"] == users[0] and revs.demo_users[0]["email"] == "amazon1@example.com"
    st = revs.of(items[0])               # the demo user's review is counted from the DB, not from here
    assert st.count == 1 and st.dist == [1, 0, 0, 0, 0]
    assert [r.user_id for r in revs.page(items[0], 10, 0)] == ["someone"]
    mine = revs.by_user(users[0])
    assert [r.title for r in mine] == ["Love it", "", ""] and mine[0].text == "Small softgels, easy."
    assert revs.count_by_user(users[0]) == 3

    # 원본 파일이 바뀌면 다시 만들어야 하고, 그 전까지는 별점·개수만 (본문 없음)
    assert built_for(out, src) == bundle.manifest["modelVersion"]
    src.write_text(src.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert built_for(out, src) is None
    stale = DatasetReviews(out, bundle)
    assert not stale.texts_ok and stale.of(items[0]).count == 1
    assert stale.page(items[0], 10, 0)[0].text.startswith("(원본")


def test_build_stops_cleanly_when_the_disk_is_full(tmp_path, monkeypatch):
    import shutil
    from collections import namedtuple

    import pytest

    from app.amazon_build import NotEnoughDisk
    src = tmp_path / "interactions.jsonl"
    src.write_text(json.dumps({"user_id": "u", "item_id": bundle.items[0].id, "review": "x", "timestamp": 1,
                               "rating": 5}) + "\n", encoding="utf-8")
    Usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: Usage(1, 1, 1000))
    with pytest.raises(NotEnoughDisk):
        build([src], config.BUNDLE_DIR, tmp_path / "amazon")
    assert not (tmp_path / "amazon" / "reviews.sqlite.tmp").exists()
    with pytest.raises(ValueError):
        build([tmp_path / "x.jsonl.gz"], config.BUNDLE_DIR, tmp_path / "amazon")


def test_split_title():
    assert split_title("Great\nworks") == ("Great", "works")
    assert split_title("no title here") == ("", "no title here")
    assert split_title("x" * 200 + "\nbody")[0] == ""


def test_admin_overview_and_rows_hide_secrets():
    with TestClient(app) as c:
        c.post("/auth/signup", json={"email": "admin-view@example.com", "password": "password123", "agree_terms": True,
                                     "name": "관리", "nickname": "adminview", "sex": None, "birth_date": None})
        o = c.get("/admin/overview").json()
        dbs = {d["id"]: d for d in o["databases"]}
        assert {"users", "orders", "reviews"} <= {t["name"] for t in dbs["service"]["tables"]}
        assert dbs["amazon"]["tables"] == []                     # tests run without a review DB
        r = c.get("/admin/db/service/auth_identities?q=admin-view").json()
        col = r["columns"].index("password_hash")
        assert r["total"] == 1 and r["rows"][0][col] == "(가림)"
        assert c.get("/admin/db/service/no_such_table").status_code == 404
        assert c.get('/admin/db/service/users";DROP TABLE users;--').status_code == 404


def test_weak_demo_passwords_are_replaced(tmp_path, monkeypatch):
    """예전 amazon1234 는 브라우저가 '유출된 비밀번호'로 경고한다: 무작위 비밀번호로 바꾸고 파일에도 쓴다."""
    from app import seed
    from app.engine import reviews
    users = [{"model_user_id": "U0001", "email": "weak@example.com", "password": "amazon1234", "nickname": "약한비번"}]
    monkeypatch.setattr(reviews, "demo_users", users)
    monkeypatch.setattr(reviews, "folder", tmp_path)
    assert seed.upgrade_weak_passwords()
    pw = users[0]["password"]
    assert pw != "amazon1234" and pw.startswith("oni-") and len(pw) >= 16
    assert json.loads((tmp_path / "demo_users.json").read_text(encoding="utf-8"))[0]["password"] == pw
    assert not seed.upgrade_weak_passwords()
