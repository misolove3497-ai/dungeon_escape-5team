"""DB 패키지: SQLite 접근(Database)과 스키마·더미데이터 스크립트를 모아둔 곳."""
from db.database import Database, DatabaseError

__all__ = ["Database", "DatabaseError"]
