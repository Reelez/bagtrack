from sqlalchemy import text

from app.core import database
from app.core.database import build_engine, get_db


def test_sqlite_engine_enforces_foreign_keys() -> None:
    engine = build_engine("sqlite://")
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    engine.dispose()


def test_get_db_yields_and_closes_session(monkeypatch) -> None:
    engine = build_engine("sqlite://")
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    database.get_session_factory.cache_clear()
    try:
        generator = get_db()
        session = next(generator)
        assert session.execute(text("SELECT 1")).scalar() == 1
        generator.close()
    finally:
        database.get_session_factory.cache_clear()
        engine.dispose()
