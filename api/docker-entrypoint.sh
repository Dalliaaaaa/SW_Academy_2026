#!/bin/sh
# 처음 켤 때: 리뷰 본문 원본(interactions.jsonl, 약 1.4GB)이 없고 REVIEWS_URL 이 있으면 구글 드라이브에서 받는다.
# 받지 못해도 서버는 켜진다 (리뷰 수·별점은 보이고, 리뷰 글·리뷰 요약만 비어 있음).
set -e
RAW_DIR=/app/data/raw
RAW="$RAW_DIR/interactions.jsonl"

if [ ! -f "$RAW" ] && [ -n "$REVIEWS_URL" ]; then
  echo "[oni] 리뷰 본문 원본을 받는 중이에요 (약 1.4GB, 처음 한 번만): $REVIEWS_URL"
  mkdir -p "$RAW_DIR"
  TMP="$RAW_DIR/download.tmp"
  OK=0
  case "$REVIEWS_URL" in
    *"/folders/"*)                                  # 드라이브 폴더 링크: 폴더째 받아서 리뷰 파일을 고른다
      ID=$(echo "$REVIEWS_URL" | sed -E 's#.*/folders/([A-Za-z0-9_-]+).*#\1#')
      rm -rf "$RAW_DIR/folder.tmp"
      if gdown --folder "https://drive.google.com/drive/folders/$ID" -O "$RAW_DIR/folder.tmp"; then
        F=$(find "$RAW_DIR/folder.tmp" -type f \( -name 'interactions*.zip' -o -name 'interactions*.jsonl' \
              -o -name 'interactions*.gz' -o -name '*.zip' \) | head -n 1)
        [ -n "$F" ] && mv "$F" "$TMP" && OK=1
      fi
      rm -rf "$RAW_DIR/folder.tmp" ;;
    *)
      gdown --fuzzy "$REVIEWS_URL" -O "$TMP" && OK=1 ;;
  esac
  if [ "$OK" = 1 ]; then
    python - "$TMP" "$RAW" <<'PY' || echo "[oni] 받은 파일을 풀지 못했어요. README '리뷰 본문 받기'를 보고 직접 넣어 주세요."
import gzip, shutil, sys, zipfile
src, dst = sys.argv[1], sys.argv[2]
if zipfile.is_zipfile(src):                       # Finder '압축'으로 만든 zip (__MACOSX 는 건너뜀)
    with zipfile.ZipFile(src) as z:
        name = next(n for n in z.namelist()
                    if n.endswith("interactions.jsonl") and not n.startswith("__MACOSX"))
        with z.open(name) as f, open(dst, "wb") as out:
            shutil.copyfileobj(f, out, 1 << 20)
else:
    with open(src, "rb") as f:
        gz = f.read(2) == b"\x1f\x8b"
    opener = gzip.open if gz else open
    with opener(src, "rb") as f, open(dst, "wb") as out:
        shutil.copyfileobj(f, out, 1 << 20)
print("[oni] 리뷰 본문 원본 준비 완료:", dst)
PY
  else
    echo "[oni] 리뷰 본문 원본을 받지 못했어요 (링크·인터넷 확인). 리뷰 글 없이 켭니다."
  fi
  rm -f "$TMP"
fi

exec "$@"
