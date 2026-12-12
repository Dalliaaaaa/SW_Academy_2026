"""raw/interactions.jsonl (아마존 리뷰) -> api/data/amazon. 서버가 켜질 때 알아서 하므로 보통은 필요 없다.

    python tools/build_amazon_data.py ~/Downloads/supplement-kg-v2/data/supplement/raw/interactions.jsonl
    (본문은 복사하지 않고 원본에서 읽으므로 압축하지 않은 원본 파일을 그 자리에 두어야 한다)

    --bundle  SPiKE export 폴더 (기본: 서버와 같은 BUNDLE_DIR)
    --out     기본 AMAZON_DIR (api/data/amazon)
    --seed    데이터셋 사용자 3명을 고르는 난수 (기본 2026). 바꾸면 다른 3명 → python -m app.seed --reset

만드는 것과 규칙은 app/amazon_build.py 맨 위 설명.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    from app import config
    from app.amazon_build import build
    p = argparse.ArgumentParser(description="interactions.jsonl -> 아마존 리뷰 DB")
    p.add_argument("inputs", nargs="*", type=Path, help="interactions.jsonl (없으면 AMAZON_RAW 기본 위치)")
    p.add_argument("--bundle", type=Path, default=config.BUNDLE_DIR)
    p.add_argument("--out", type=Path, default=config.AMAZON_DIR)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--users", type=int, default=3)
    a = p.parse_args(argv)
    inputs = a.inputs or ([config.AMAZON_RAW] if config.AMAZON_RAW else [])
    if not inputs:
        print("오류: interactions.jsonl 을 찾지 못했습니다. 경로를 주거나 AMAZON_RAW 를 정하세요")
        return 2
    if a.bundle == config.DEMO_BUNDLE_DIR:
        print("오류: 데모 번들입니다. --bundle 로 실제 export 폴더를 주세요")
        return 2
    from app.amazon_build import NotEnoughDisk
    try:
        build(inputs, a.bundle, a.out, a.seed, a.users)
    except (NotEnoughDisk, ValueError) as e:
        print(f"오류: {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
