"""The Alembic migration must build the same schema as the ORM models."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.models.base import Base

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "users",
    "flights",
    "bags",
    "bag_events",
    "claims",
    "notifications",
}


@pytest.fixture
def migrated_url(tmp_path: Path) -> str:
    url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return url


def test_upgrade_creates_all_tables(migrated_url: str) -> None:
    engine = create_engine(migrated_url)
    tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES <= tables
    assert "alembic_version" in tables
    index_names = {i["name"] for i in inspect(engine).get_indexes("claims")}
    assert "uq_claims_open_bag_id" in index_names
    engine.dispose()


def test_migration_matches_models(migrated_url: str) -> None:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)
    engine.dispose()
    assert diff == []


def test_downgrade_removes_tables(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'down.db').as_posix()}"
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    engine = create_engine(url)
    assert EXPECTED_TABLES.isdisjoint(inspect(engine).get_table_names())
    engine.dispose()
