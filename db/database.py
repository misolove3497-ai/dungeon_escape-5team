"""
db/database.py
==============
SQLite DB 접근을 한곳에 모아둔 저장 계층.

- 게임 코드(monsters, game 등)는 sqlite3 를 직접 쓰지 않고 이 Database 클래스만 사용합니다.
- DB 파일 위치: db/game.db  (git 에 올리지 않고 각 컴퓨터에서 자동으로 만들어집니다)
- 테이블 정의: db/schema.sql
- 몬스터 초기 데이터: db/monster_data.py

자동 생성
---------
DB 를 처음 쓰는 순간(예: 첫 전투) DB 파일·테이블이 없으면 만들고,
몬스터 기본 데이터가 없으면 넣습니다. 그래서 새 컴퓨터에서도 따로 준비 없이
'python main.py' 만 실행하면 됩니다. 이미 있는 데이터는 바꾸지 않습니다.

UPDATE.md 의 저장/이어하기 기능(save_game, load_game 등)도
이 클래스에 메서드로, 테이블은 schema.sql 에 추가하면 됩니다.
"""
import sqlite3
from pathlib import Path

from core.exceptions import GameError
from db.monster_data import MONSTER_TYPES, STAGE_MONSTERS

DB_DIR = Path(__file__).resolve().parent
DB_PATH = DB_DIR / "game.db"
SCHEMA_PATH = DB_DIR / "schema.sql"


class DatabaseError(GameError):
    """DB 생성·읽기·쓰기에 실패했을 때 발생하는 예외.

    sqlite3.Error 를 이 예외로 바꿔서, 게임의 예외 계층(GameError)을 유지합니다.
    """
    pass


class Database:
    """SQLite DB 연결, 자동 초기화, 조회를 담당하는 클래스."""

    # 이번 실행에서 이미 초기화를 확인한 DB 파일 경로들 (매번 검사하지 않기 위함)
    _initialized_paths = set()

    def __init__(self, path=DB_PATH):
        """사용할 DB 파일 경로를 정한다.

        Args:
            path (Path | str): DB 파일 경로 (기본값: db/game.db, 테스트용 임시 DB 지정 가능)
        """
        self.__path = Path(path)

    @property
    def path(self):
        """DB 파일 경로 (읽기 전용)."""
        return self.__path

    def initialize(self):
        """DB 파일·테이블이 없으면 만들고, 몬스터 기본 데이터가 없으면 넣는다.

        여러 번 호출해도 안전하다:
        - 테이블은 IF NOT EXISTS 로 만들어 기존 테이블을 지우지 않는다.
        - 기본 데이터는 INSERT OR IGNORE 로 넣어, 이미 있는 행(수정한 값 포함)은 바꾸지 않는다.

        Raises:
            DatabaseError: DB 파일을 만들거나 쓰는 데 실패한 경우
        """
        try:
            conn = sqlite3.connect(self.__path)  # 파일이 없으면 여기서 새로 생성됨
            try:
                with conn:  # 하나의 트랜잭션: 중간에 실패하면 전부 취소
                    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
                    conn.executemany(
                        "INSERT OR IGNORE INTO monster_type "
                        "(type_key, name, base_hp, base_atk, hp_growth, atk_growth) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        MONSTER_TYPES,
                    )
                    conn.executemany(
                        "INSERT OR IGNORE INTO stage_monster (floor, slot, type_key, count) "
                        "VALUES (?, ?, ?, ?)",
                        STAGE_MONSTERS,
                    )
            finally:
                conn.close()
        except (sqlite3.Error, OSError) as e:
            raise DatabaseError(f"DB 초기화에 실패했습니다 ({self.__path}): {e}") from e
        Database._initialized_paths.add(self.__path)

    def reset_monster_data(self):
        """몬스터 테이블을 비우고 기본 데이터로 다시 채운다. (db/seed.py 에서 사용)

        몬스터 테이블만 지우므로 다른 기능(플레이어 저장 등)의 데이터는 그대로 남는다.

        Raises:
            DatabaseError: DB 작업에 실패한 경우
        """
        self.initialize()
        try:
            conn = sqlite3.connect(self.__path)
            try:
                with conn:
                    conn.execute("DELETE FROM stage_monster")
                    conn.execute("DELETE FROM monster_type")
            finally:
                conn.close()
        except sqlite3.Error as e:
            raise DatabaseError(f"몬스터 데이터 초기화에 실패했습니다: {e}") from e
        self.initialize()

    def _connect(self):
        """DB 에 연결한다. 이번 실행에서 처음이면 자동 초기화부터 한다.

        Returns:
            sqlite3.Connection: 결과 행을 이름으로 꺼낼 수 있는(Row) 연결 객체

        Raises:
            DatabaseError: 초기화나 연결에 실패한 경우
        """
        if self.__path not in Database._initialized_paths or not self.__path.exists():
            self.initialize()
        try:
            conn = sqlite3.connect(self.__path)
        except sqlite3.Error as e:
            raise DatabaseError(f"DB 연결에 실패했습니다: {e}") from e
        conn.row_factory = sqlite3.Row
        return conn

    def load_stage_monsters(self, floor):
        """해당 층에 등장하는 몬스터 구성과 능력치를 읽어온다.

        Args:
            floor (int): 층 번호

        Returns:
            list[dict]: 등장 순서(slot)대로 정렬된 목록. 각 항목의 키:
                type_key, name, base_hp, base_atk, hp_growth, atk_growth, count
                해당 층 데이터가 없으면 빈 리스트.

        Raises:
            DatabaseError: DB 초기화나 조회에 실패한 경우
        """
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT t.type_key, t.name, t.base_hp, t.base_atk,
                       t.hp_growth, t.atk_growth, s.count
                FROM stage_monster AS s
                JOIN monster_type AS t ON t.type_key = s.type_key
                WHERE s.floor = ?
                ORDER BY s.slot
                """,
                (floor,),
            ).fetchall()
        except sqlite3.Error as e:
            raise DatabaseError(f"몬스터 데이터를 읽는 중 오류가 발생했습니다: {e}") from e
        finally:
            conn.close()
        return [dict(row) for row in rows]
