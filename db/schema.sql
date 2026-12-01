-- ============================================================
-- db/schema.sql
-- 몬스터 데이터용 SQLite 테이블 정의
--
-- db/database.py 가 게임 실행 중 DB 를 처음 쓸 때 이 파일을 실행합니다.
-- IF NOT EXISTS 이므로 테이블이 이미 있으면 아무것도 바꾸지 않습니다.
-- (기존 데이터를 지우지 않음 → 다른 팀원의 저장 테이블과 같은 DB 파일을 써도 안전)
--
-- 다른 기능(플레이어 저장 등)의 테이블도 같은 방식(IF NOT EXISTS)으로 추가하면 됩니다.
-- ============================================================

-- 몬스터 종류별 기본 능력치 (1층 기준)
--   type_key   : 코드의 클래스와 연결되는 키 (slime / goblin / boss)
--                -> monsters/monster.py 의 MONSTER_CLASSES 와 같아야 합니다.
--   name       : 화면에 표시되는 이름
--   base_hp    : 1층 기준 체력
--   base_atk   : 1층 기준 공격력
--   hp_growth  : 층이 1 오를 때마다 체력 증가 비율 (0.25 = 25%)
--   atk_growth : 층이 1 오를 때마다 공격력 증가 비율
CREATE TABLE IF NOT EXISTS monster_type (
    type_key   TEXT    PRIMARY KEY,
    name       TEXT    NOT NULL,
    base_hp    INTEGER NOT NULL CHECK (base_hp > 0),
    base_atk   INTEGER NOT NULL CHECK (base_atk > 0),
    hp_growth  REAL    NOT NULL DEFAULT 0.25 CHECK (hp_growth >= 0),
    atk_growth REAL    NOT NULL DEFAULT 0.15 CHECK (atk_growth >= 0)
);

-- 층별 등장 몬스터 구성
--   floor      : 층 번호 (1 ~ 5)
--   slot       : 같은 층 안에서 등장 순서
--   type_key   : 등장하는 몬스터 종류
--   count      : 마리 수
CREATE TABLE IF NOT EXISTS stage_monster (
    floor      INTEGER NOT NULL CHECK (floor BETWEEN 1 AND 5),
    slot       INTEGER NOT NULL,
    type_key   TEXT    NOT NULL REFERENCES monster_type(type_key),
    count      INTEGER NOT NULL CHECK (count > 0),
    PRIMARY KEY (floor, slot)
);
