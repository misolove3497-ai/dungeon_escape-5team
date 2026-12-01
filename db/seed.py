"""
db/seed.py
==========
몬스터 데이터를 기본값(db/monster_data.py)으로 되돌리는 테스트용 스크립트.

실행 방법 (프로젝트 최상위 폴더에서):
    python db/seed.py

- 게임은 DB 가 없으면 자동으로 만들기 때문에, 평소에는 실행할 필요가 없습니다.
- 테스트하면서 DB 의 몬스터 수치를 바꿨다가 원래대로 돌리고 싶을 때 사용합니다.
- 몬스터 테이블만 초기화하므로 다른 기능(플레이어 저장 등)의 데이터는 지워지지 않습니다.
"""
import sys
from pathlib import Path

# 'python db/seed.py' 로 실행해도 프로젝트 패키지(core, db)를 import 할 수 있게 최상위 폴더를 경로에 추가
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.database import Database  # noqa: E402  (경로 추가 후 import)
from db.monster_data import MONSTER_TYPES, STAGE_MONSTERS  # noqa: E402


def seed():
    """몬스터 테이블을 비우고 기본 데이터를 다시 넣은 뒤 결과를 출력한다."""
    db = Database()
    db.reset_monster_data()
    print(f"몬스터 데이터 초기화 완료: {db.path}")
    print(f"  monster_type  : {len(MONSTER_TYPES)}건")
    print(f"  stage_monster : {len(STAGE_MONSTERS)}건")


if __name__ == "__main__":
    seed()
