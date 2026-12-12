"""Amazon reviews of the dataset (raw/interactions.jsonl), read-only, next to the members' own reviews in the DB.

app/amazon_build.py writes AMAZON_DIR:
  reviews.sqlite    an index of every review of the bundle's items: item, rating, time, and where the review's
                    line is in the original interactions.jsonl (user_reviews: the dataset's model users' reviews). The text is read from that file when a page
                    of reviews is shown (the texts would be over 1GB copied). item_stats: counts and rating sums.
  demo_users.json   the 3 dataset users seeded as members (seed.py)

The seeded users' reviews are copied into the DB as their own (so they can edit them on the web). Here those
copies' originals are left out of the lists, and the counts take the DB copies instead, so nothing shows twice.
Without AMAZON_DIR the server runs as before: counts are 0 and lists hold only members' reviews.
"""

import json
import os
import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from .amazon_build import split_title, user_key
from .bundle import Bundle

log = logging.getLogger("uvicorn.error")

# 리뷰 목록 정렬. 원본에 '도움이 됨' 수가 없어서 도움순은 두지 않는다.
SORTS = {"recent": "ts DESC", "rating_high": "rating DESC, ts DESC", "rating_low": "rating ASC, ts DESC"}
MISSING_TEXT = "(원본 리뷰 파일을 찾을 수 없어 본문을 보여 줄 수 없어요)"


@dataclass
class Stats:
    count: int = 0
    rating_sum: float = 0.0
    dist: list[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])     # 1★ .. 5★

    @property
    def avg(self) -> float | None:
        return round(self.rating_sum / self.count, 2) if self.count else None


@dataclass
class AmazonReview:
    id: str
    item_id: str
    user_id: str
    rating: int
    title: str
    text: str
    ts: int                 # milliseconds since 1970 (UTC)
    verified: bool = False  # not in the dataset
    helpful: int = 0        # not in the dataset


def _locate(recorded: Path, size: int) -> Path:
    """리뷰 원본 파일 찾기. 만들 때의 경로에 없으면(다른 컴퓨터·Docker) 같은 이름·크기의 파일을
    AMAZON_RAW 나 api/data/raw/ 에서 찾는다."""
    if recorded.exists():
        return recorded
    api_dir = Path(__file__).resolve().parents[1]
    for c in (os.getenv("AMAZON_RAW") or "", str(api_dir / "data" / "raw" / recorded.name)):
        if c and Path(c).name == recorded.name and Path(c).exists() and Path(c).stat().st_size == size:
            return Path(c)
    return recorded


class DatasetReviews:
    def __init__(self, folder: Path | None = None, bundle: Bundle | None = None):
        self.folder = folder
        self.stats: dict[str, Stats] = {}
        self.demo_users: list[dict] = []
        self.seeded: set[str] = set()              # dataset user ids that are members (their reviews live in the DB)
        self._seeded_keys: tuple[int, ...] = ()
        self._seeded_at: dict[int, list] = {}      # item number -> [(src, off)] of the seeded users' reviews
        self.sources: dict[int, Path] = {}         # src -> original interactions.jsonl
        self.texts_ok = False
        self._db: sqlite3.Connection | None = None
        self._row: dict[str, int] = {}             # item id -> item number in the DB
        self._id: dict[int, str] = {}
        if not folder:
            return
        path = folder / "reviews.sqlite"
        if not path.exists():
            return
        self._db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        for item, item_id in self._db.execute("SELECT item, item_id FROM items"):
            self._row[item_id], self._id[item] = item, item_id
        for item_id, n, s, *dist in self._db.execute(
                "SELECT item_id, n, rating_sum, r1, r2, r3, r4, r5 FROM item_stats"):
            if bundle is None or item_id in bundle.by_id:
                self.stats[item_id] = Stats(n, s, list(dist))
        self.texts_ok = True
        for src, p, size in self._db.execute("SELECT src, path, size FROM sources"):
            path = _locate(Path(p), size)
            self.sources[src] = path
            if not path.exists() or path.stat().st_size != size:
                self.texts_ok = False
                log.warning("리뷰 원본 파일이 없거나 바뀌었습니다: %s (본문 없이 별점·개수만 보여요)", p)
        users = folder / "demo_users.json"
        if users.exists():
            self.demo_users = json.loads(users.read_text(encoding="utf-8"))
            self.seeded = {u["model_user_id"] for u in self.demo_users}
            self._seeded_keys = tuple(user_key(u) for u in self.seeded)
            self._drop_seeded_from_stats()

    def _drop_seeded_from_stats(self) -> None:
        """The seeded users' reviews are counted from the DB (they may edit or delete them there)."""
        if not self._db or not self._seeded_keys:
            return
        marks = ",".join("?" * len(self._seeded_keys))
        for item, rating, src, off in self._db.execute(
                f"SELECT item, rating, src, off FROM user_reviews WHERE user IN ({marks})", self._seeded_keys):
            self._seeded_at.setdefault(item, []).append((src, off))
            st = self.stats.get(self._id.get(item, ""))
            if st and st.count:
                st.count -= 1
                st.rating_sum -= rating
                st.dist[int(rating) - 1] -= 1

    # ---------- reading ----------
    def _lines(self, rows) -> list[dict | None]:
        """The original JSON lines for (src, off) pairs, opened once per file."""
        out: list[dict | None] = [None] * len(rows)
        if not self.texts_ok:
            return out
        by_src: dict[int, list] = {}
        for n, (src, off) in enumerate(rows):
            by_src.setdefault(src, []).append((n, off))
        for src, wanted in by_src.items():
            try:
                with open(self.sources[src], "rb") as f:
                    for n, off in wanted:
                        f.seek(off)
                        try:
                            out[n] = json.loads(f.readline())
                        except ValueError:
                            out[n] = None
            except OSError:
                pass
        return out

    def _out(self, rows) -> list[AmazonReview]:
        """rows: (item, ts, src, off, rating)."""
        lines = self._lines([(r[2], r[3]) for r in rows])
        res = []
        for (item, ts, src, off, rating), line in zip(rows, lines):
            title, text = split_title(line.get("review", "")) if line else ("", MISSING_TEXT)
            res.append(AmazonReview(f"amz{src}_{off}", self._id.get(item, ""), (line or {}).get("user_id", ""),
                                    int(rating), title, text, int(ts or 0) * 1000))
        return res

    @property
    def available(self) -> bool:
        return self._db is not None

    def summary(self) -> str:
        if not self._db:
            return "none"
        return f"{sum(s.count for s in self.stats.values()):,} reviews on {len(self.stats):,} items, " \
               f"{len(self.demo_users)} demo users" + ("" if self.texts_ok else ", texts missing")

    def of(self, item_id: str) -> Stats:
        return self.stats.get(item_id) or Stats()

    def page(self, item_id: str, limit: int, offset: int, sort: str = "recent") -> list[AmazonReview]:
        if not self._db or limit <= 0 or item_id not in self._row:
            return []
        item = self._row[item_id]
        skip = self._seeded_at.get(item, [])
        cond = "".join(" AND NOT (src = ? AND off = ?)" for _ in skip)
        rows = self._db.execute(
            f"SELECT item, ts, src, off, rating FROM reviews WHERE item = ?{cond} "
            f"ORDER BY {SORTS.get(sort, SORTS['recent'])} LIMIT ? OFFSET ?",
            (item, *(x for pair in skip for x in pair), limit, offset)).fetchall()
        return self._out(rows)

    def by_user(self, user_id: str) -> list[AmazonReview]:
        """One dataset user's reviews of the bundle's items, oldest first (used to seed the demo members)."""
        if not self._db:
            return []
        rows = self._db.execute("SELECT item, ts, src, off, rating FROM user_reviews WHERE user = ? ORDER BY ts",
                                (user_key(user_id),)).fetchall()
        out = self._out(rows)
        return [r for r in out if r.user_id in ("", user_id)]     # "" = text missing; the hash already matched

    def count_by_user(self, user_id: str) -> int:
        """The user's reviews of the bundle's items, all of them (no file reads)."""
        if not self._db:
            return 0
        return self._db.execute("SELECT COUNT(*) FROM user_reviews WHERE user = ?",
                                (user_key(user_id),)).fetchone()[0]

    def lines_for(self, places: list[tuple[int, int]]) -> list[dict | None]:
        """(개발용 화면) (src, off) -> 원본 줄."""
        return self._lines(places) if self._db else [None] * len(places)


def load_reviews(folder: Path | None, bundle: Bundle) -> DatasetReviews:
    return DatasetReviews(folder if folder and folder.exists() else None, bundle)
