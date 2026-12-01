"""
db/monster_data.py
==================
몬스터 기본(초기) 데이터.

- 게임을 처음 실행해 DB 가 비어 있으면 db/database.py 가 이 데이터를 자동으로 넣습니다.
- db/seed.py 로 몬스터 데이터를 초기화할 때도 이 데이터를 사용합니다.
- 밸런스를 바꾸고 싶으면 여기 수치를 고친 뒤 'python db/seed.py' 로 다시 넣으세요.
"""

# (type_key, name, base_hp, base_atk, hp_growth, atk_growth)
MONSTER_TYPES = [
    ("slime",  "슬라임",    25, 4, 0.25, 0.15),
    ("goblin", "고블린",    40, 7, 0.25, 0.15),
    ("boss",   "오거 보스", 60, 8, 0.25, 0.15),
]

# (floor, slot, type_key, count) : 층이 올라갈수록 종류가 강해지고 수가 늘어납니다.
STAGE_MONSTERS = [
    (1, 1, "slime",  2),
    (2, 1, "slime",  3),
    (3, 1, "goblin", 2),
    (4, 1, "goblin", 2),
    (4, 2, "slime",  1),
    (5, 1, "boss",   1),
    (5, 2, "goblin", 1),
]
