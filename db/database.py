"""SQLite 저장 계층.

게임 진행 상황(캐릭터, 인벤토리, 열린/클리어한 스테이지)을 파일 DB에 저장하고
불러온다. 표준 라이브러리 sqlite3만 사용하므로 별도 설치가 필요 없다.

테이블:
    drop_rate      (몬스터별 아이템 드랍 확률 표. 값을 고치면 확률이 바뀐다)
    save_slot      (슬롯 1~3별 캐릭터 상태, 열린 스테이지, 이어할 스테이지)
    cleared_stage  (슬롯별 클리어한 스테이지)
    inventory_item (슬롯별 인벤토리 아이템, position 순서 유지)
"""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from core.exceptions import DatabaseError, SaveNotFoundError
from db.monster_data import MONSTER_TYPES, STAGE_MONSTERS

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "game.db"  # DB 파일은 db 폴더에 함께 보관
MAX_SLOTS = 3  # 캐릭터 저장 슬롯 개수

_SCHEMA = """
CREATE TABLE IF NOT EXISTS save_slot (
    id               INTEGER PRIMARY KEY,
    character_class  TEXT    NOT NULL,
    name             TEXT    NOT NULL,
    hp               INTEGER NOT NULL,
    max_hp           INTEGER NOT NULL,
    atk              INTEGER NOT NULL,
    defense          INTEGER NOT NULL DEFAULT 0,
    mp               INTEGER,
    highest_unlocked INTEGER NOT NULL,
    current_stage    INTEGER NOT NULL DEFAULT 1,
    updated_at       TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS cleared_stage (
    slot_id INTEGER NOT NULL,
    stage   INTEGER NOT NULL,
    PRIMARY KEY (slot_id, stage)
);
CREATE TABLE IF NOT EXISTS inventory_item (
    slot_id   INTEGER NOT NULL,
    position  INTEGER NOT NULL,
    item_type TEXT    NOT NULL,
    name      TEXT    NOT NULL,
    price     INTEGER NOT NULL,
    value     INTEGER NOT NULL,
    PRIMARY KEY (slot_id, position)
);
CREATE TABLE IF NOT EXISTS drop_rate (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    monster_type TEXT    NOT NULL,
    item_type    TEXT    NOT NULL,
    name         TEXT    NOT NULL,
    price        INTEGER NOT NULL,
    value        INTEGER NOT NULL,
    chance       REAL    NOT NULL CHECK (chance >= 0 AND chance <= 100)
);
CREATE TABLE IF NOT EXISTS equipment_item (
    slot_id   INTEGER NOT NULL,
    part      TEXT    NOT NULL,
    item_type TEXT    NOT NULL,
    name      TEXT    NOT NULL,
    price     INTEGER NOT NULL,
    value     INTEGER NOT NULL,
    PRIMARY KEY (slot_id, part)
);
"""


# 몬스터 드랍 기본표: (몬스터 종류, 아이템 종류, 이름, 가격, 수치, 확률%)
# 몬스터 종류는 클래스 이름(Slime/Goblin/Boss)이며 "*" 는 모든 몬스터를 뜻한다.
# DB의 drop_rate 테이블이 비어 있을 때 이 값으로 채워지며, 이후에는 DB 값을 고치면 확률이 바뀐다.
DEFAULT_DROPS = [
    ("Slime", "Potion", "회복 물약", 30, 30, 20.0),
    ("Goblin", "Potion", "회복 물약", 30, 30, 30.0),
    ("Goblin", "Weapon", "고블린 몽둥이", 70, 4, 8.0),
    ("Goblin", "Armor", "고블린 가죽 갑옷", 70, 1, 8.0),
    ("Goblin", "Helmet", "고블린 투구", 60, 15, 8.0),
    ("Boss", "Potion", "큰 회복 물약", 60, 60, 60.0),
    ("Boss", "Weapon", "오거의 대검", 150, 8, 20.0),
    ("Boss", "Armor", "오거 갑옷", 150, 3, 20.0),
    ("Boss", "Helmet", "오거 투구", 140, 40, 20.0),
]


class Database:
    """게임 진행 상황을 SQLite 파일에 저장/불러오기 한다.

    sqlite3 오류는 모두 DatabaseError로 바꿔서 던지므로,
    호출하는 쪽은 GameError 계층만 처리하면 된다.
    """

    def __init__(self, path=DEFAULT_DB_PATH):
        """DB 파일 경로를 정하고 테이블을 준비한다.

        Args:
            path (str | Path): DB 파일 경로 (폴더가 없으면 만든다)

        Raises:
            DatabaseError: 파일/테이블을 준비하지 못한 경우
        """
        self.__path = Path(path)
        try:
            self.__path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise DatabaseError(f"저장 폴더를 만들 수 없습니다: {e}") from e
        with self.__connect() as conn:
            conn.executescript(_SCHEMA)
            self.__init_monster_tables(conn)
            # 이전 버전 DB(current_stage, defense 열 없음)를 사용 중이면 열을 추가한다.
            columns = [r[1] for r in conn.execute("PRAGMA table_info(save_slot)")]
            if "current_stage" not in columns:
                conn.execute("ALTER TABLE save_slot"
                             " ADD COLUMN current_stage INTEGER NOT NULL DEFAULT 1")
            # 드랍표가 비어 있으면 기본값으로 채운다 (이미 있으면 사용자가 고친 값을 유지).
            if conn.execute("SELECT COUNT(*) FROM drop_rate").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO drop_rate (monster_type, item_type, name, price, value, chance)"
                    " VALUES (?,?,?,?,?,?)", DEFAULT_DROPS)
            if "defense" not in columns:
                conn.execute("ALTER TABLE save_slot"
                             " ADD COLUMN defense INTEGER NOT NULL DEFAULT 0")

    @property
    def path(self):
        """DB 파일 경로 (읽기 전용)"""
        return self.__path

    @staticmethod
    def __init_monster_tables(conn):
        """몬스터 테이블을 만들고, 비어 있으면 기본 몬스터 데이터를 넣는다."""
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.executemany(
            "INSERT OR IGNORE INTO monster_type "
            "(type_key, name, base_hp, base_atk, hp_growth, atk_growth) VALUES (?,?,?,?,?,?)",
            MONSTER_TYPES)
        conn.executemany(
            "INSERT OR IGNORE INTO stage_monster (floor, slot, type_key, count) VALUES (?,?,?,?)",
            STAGE_MONSTERS)

    def reset_monster_data(self):
        """몬스터 테이블을 비우고 기본 데이터를 다시 넣는다 (db/seed.py 에서 사용)."""
        with self.__connect() as conn:
            conn.execute("DELETE FROM stage_monster")
            conn.execute("DELETE FROM monster_type")
            self.__init_monster_tables(conn)

    def load_stage_monsters(self, floor):
        """해당 층에 등장하는 몬스터 구성과 능력치를 읽어온다.

        Returns:
            list[dict]: slot 순서대로 type_key, name, base_hp, base_atk,
                        hp_growth, atk_growth, count. 데이터가 없으면 빈 리스트.

        Raises:
            DatabaseError: DB 조회에 실패한 경우
        """
        with self.__connect() as conn:
            rows = conn.execute(
                "SELECT t.type_key, t.name, t.base_hp, t.base_atk, t.hp_growth,"
                " t.atk_growth, s.count FROM stage_monster AS s"
                " JOIN monster_type AS t ON t.type_key = s.type_key"
                " WHERE s.floor = ? ORDER BY s.slot", (floor,)).fetchall()
        keys = ("type_key", "name", "base_hp", "base_atk", "hp_growth", "atk_growth", "count")
        return [dict(zip(keys, row)) for row in rows]

    def load_drops(self):
        """몬스터 드랍표를 DB에서 읽어 온다.

        Returns:
            list[dict]: 행마다 monster_type, item_type, name, price, value, chance(%)

        Raises:
            DatabaseError: DB 조회에 실패한 경우
        """
        with self.__connect() as conn:
            rows = conn.execute(
                "SELECT monster_type, item_type, name, price, value, chance"
                " FROM drop_rate ORDER BY id").fetchall()
        keys = ("monster_type", "item_type", "name", "price", "value", "chance")
        return [dict(zip(keys, row)) for row in rows]

    def has_save(self, slot):
        """해당 슬롯에 저장 데이터가 있는지 반환한다.

        Raises:
            DatabaseError: 슬롯 번호가 잘못되었거나 DB 조회에 실패한 경우
        """
        self.__check_slot(slot)
        with self.__connect() as conn:
            row = conn.execute("SELECT 1 FROM save_slot WHERE id = ?", (slot,)).fetchone()
        return row is not None

    def list_saves(self):
        """모든 슬롯의 저장 요약을 돌려준다 (캐릭터 선택 화면 표시용).

        Returns:
            dict[int, dict | None]: 슬롯 번호(1~MAX_SLOTS) → 요약(character_class, name,
            hp, max_hp, current_stage). 비어 있는 슬롯은 None

        Raises:
            DatabaseError: DB 조회에 실패한 경우
        """
        saves = {slot: None for slot in range(1, MAX_SLOTS + 1)}
        with self.__connect() as conn:
            rows = conn.execute(
                "SELECT id, character_class, name, hp, max_hp, current_stage"
                " FROM save_slot").fetchall()
        for slot, cls, name, hp, max_hp, stage in rows:
            if slot in saves:
                saves[slot] = {"character_class": cls, "name": name, "hp": hp,
                               "max_hp": max_hp, "current_stage": stage}
        return saves

    def save_game(self, state, slot):
        """진행 상황을 한 번의 트랜잭션으로 저장한다 (기존 슬롯은 덮어쓴다).

        Args:
            state (dict): player(dict), inventory(list[dict]), equipment(dict[str, dict],
                          부위 -> 착용 장비), highest_unlocked(int),
                          current_stage(int, 이어할 스테이지), cleared(iterable[int])
            slot (int): 저장 슬롯 번호 (1~MAX_SLOTS)

        Raises:
            DatabaseError: 슬롯 번호가 잘못되었거나 저장에 실패한 경우
                           (이때 기존 저장은 그대로 남는다)
        """
        self.__check_slot(slot)
        player = state["player"]
        try:
            with self.__connect() as conn:  # with: 성공 시 commit, 예외 시 rollback
                self.__delete_slot(conn, slot)
                conn.execute(
                    "INSERT INTO save_slot (id, character_class, name, hp, max_hp, atk,"
                    " defense, mp, highest_unlocked, current_stage, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (slot, player["character_class"], player["name"], player["hp"],
                     player["max_hp"], player["atk"], player.get("defense", 0), player.get("mp"),
                     state["highest_unlocked"], state["current_stage"],
                     datetime.now().isoformat(timespec="seconds")),
                )
                conn.executemany(
                    "INSERT INTO cleared_stage (slot_id, stage) VALUES (?, ?)",
                    [(slot, stage) for stage in sorted(set(state["cleared"]))],
                )
                conn.executemany(
                    "INSERT INTO inventory_item (slot_id, position, item_type, name, price, value)"
                    " VALUES (?,?,?,?,?,?)",
                    [(slot, pos, it["item_type"], it["name"], it["price"], it["value"])
                     for pos, it in enumerate(state["inventory"])],
                )
                conn.executemany(
                    "INSERT INTO equipment_item (slot_id, part, item_type, name, price, value)"
                    " VALUES (?,?,?,?,?,?)",
                    [(slot, part, it["item_type"], it["name"], it["price"], it["value"])
                     for part, it in state.get("equipment", {}).items()],
                )
        except (KeyError, TypeError) as e:
            raise DatabaseError(f"저장할 데이터가 올바르지 않습니다: {e!r}") from e

    def load_game(self, slot):
        """저장된 진행 상황을 불러온다.

        Args:
            slot (int): 저장 슬롯 번호

        Returns:
            dict: save_game()에 넘긴 것과 같은 모양의 상태

        Raises:
            SaveNotFoundError: 해당 슬롯에 저장이 없는 경우
            DatabaseError: 슬롯 번호가 잘못되었거나 DB 조회에 실패한 경우
        """
        self.__check_slot(slot)
        with self.__connect() as conn:
            row = conn.execute(
                "SELECT character_class, name, hp, max_hp, atk, mp, highest_unlocked,"
                " current_stage, defense FROM save_slot WHERE id = ?", (slot,)).fetchone()
            if row is None:
                raise SaveNotFoundError("저장된 게임이 없습니다.")
            cleared = [r[0] for r in conn.execute(
                "SELECT stage FROM cleared_stage WHERE slot_id = ? ORDER BY stage", (slot,))]
            items = conn.execute(
                "SELECT item_type, name, price, value FROM inventory_item"
                " WHERE slot_id = ? ORDER BY position", (slot,)).fetchall()
            equipment = conn.execute(
                "SELECT part, item_type, name, price, value FROM equipment_item"
                " WHERE slot_id = ?", (slot,)).fetchall()

        player = {"character_class": row[0], "name": row[1], "hp": row[2],
                  "max_hp": row[3], "atk": row[4], "defense": row[8]}
        if row[5] is not None:
            player["mp"] = row[5]
        return {
            "player": player,
            "inventory": [{"item_type": t, "name": n, "price": p, "value": v}
                          for t, n, p, v in items],
            "equipment": {part: {"item_type": t, "name": n, "price": pr, "value": v}
                          for part, t, n, pr, v in equipment},
            "highest_unlocked": row[6],
            "current_stage": row[7],
            "cleared": cleared,
        }

    def delete_save(self, slot):
        """해당 슬롯의 저장 데이터를 지운다.

        Raises:
            DatabaseError: 슬롯 번호가 잘못되었거나 삭제에 실패한 경우
        """
        self.__check_slot(slot)
        with self.__connect() as conn:
            self.__delete_slot(conn, slot)

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------
    @staticmethod
    def __check_slot(slot):
        """슬롯 번호가 1~MAX_SLOTS 사이의 정수인지 검사한다.

        Raises:
            DatabaseError: 범위를 벗어났거나 정수가 아닌 경우
        """
        if isinstance(slot, bool) or not isinstance(slot, int) or not 1 <= slot <= MAX_SLOTS:
            raise DatabaseError(f"슬롯 번호는 1~{MAX_SLOTS} 사이여야 합니다. (입력값: {slot!r})")

    @staticmethod
    def __delete_slot(conn, slot):
        """슬롯의 모든 테이블 데이터를 지운다 (같은 트랜잭션 안에서 호출)."""
        for table, column in (("equipment_item", "slot_id"),
                              ("inventory_item", "slot_id"),
                              ("cleared_stage", "slot_id"),
                              ("save_slot", "id")):
            conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (slot,))

    def __connect(self):
        """연결을 만들어 돌려준다. sqlite3 오류는 DatabaseError로 바꾼다.

        with 문과 함께 쓰면 commit/rollback 후 연결을 닫는다.
        """
        try:
            return _Connection(self.__path)
        except sqlite3.Error as e:
            raise DatabaseError(f"DB에 연결할 수 없습니다: {e}") from e


class _Connection:
    """with 블록이 끝나면 commit/rollback 하고 연결을 닫는 sqlite3 연결 래퍼.

    블록 안에서 발생한 sqlite3.Error는 DatabaseError로 변환한다.
    """

    def __init__(self, path):
        """DB 파일에 연결한다."""
        self._conn = sqlite3.connect(path)

    def __enter__(self):
        """with 블록에서 사용할 sqlite3 연결을 돌려준다."""
        return self._conn

    def __exit__(self, exc_type, exc, tb):
        """블록 종료 시 commit/rollback 후 연결을 닫고, sqlite3 오류는 DatabaseError로 바꾼다."""
        with closing(self._conn):
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        if exc_type is not None and issubclass(exc_type, sqlite3.Error):
            raise DatabaseError(f"DB 작업에 실패했습니다: {exc}") from exc
        return False
