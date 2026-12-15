"""The Alembic migration must build the same schema as the ORM models."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app.models.base import Base

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "users",
    "flights",
    "bags",
    "bag_events",
    "claims",
    "notifications",
    "tickets",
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


def _config(url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    return config


def _columns(engine, table: str) -> set[str]:
    return {column["name"] for column in inspect(engine).get_columns(table)}


def _index_names(engine, table: str) -> set[str]:
    return {index["name"] for index in inspect(engine).get_indexes(table)}


def _load_0001_data(engine) -> None:
    """Operational data of the 1.1.0 schema: staff, passengers, bags and claims."""
    with engine.begin() as connection:
        for statement in (
            "INSERT INTO flights (id, number, origin, destination, departure_at)"
            " VALUES (1, 'CM123', 'PTY', 'MIA', '2026-12-04 10:00:00')",
            "INSERT INTO users (id, name, email, password_hash, role) VALUES"
            " (1, 'Agent', 'agent@example.com', 'x', 'agent'),"
            " (2, 'Ana', 'ana@example.com', 'x', 'passenger')",
            "INSERT INTO bags (id, tag_code, owner_id, flight_id, description, status)"
            " VALUES (1, 'BT-000001', 2, 1, 'Blue', 'retrasado')",
            "INSERT INTO bag_events (id, bag_id, status, location, created_by)"
            " VALUES (1, 1, 'registrado', 'PTY', 1)",
            "INSERT INTO claims (id, bag_id, claimant_id, type, description, status)"
            " VALUES (1, 1, 2, 'retrasada', 'Late', 'abierto')",
            "INSERT INTO notifications (id, user_id, subject, body, related_bag_id)"
            " VALUES (1, 2, 's', 'b', 1)",
        ):
            connection.execute(text(statement))


def _count(engine, table: str) -> int:
    with engine.connect() as connection:
        return connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()  # noqa: S608


def test_0002_upgrade_empties_operational_data_and_keeps_staff_and_flights(
    tmp_path: Path,
) -> None:
    url = f"sqlite:///{(tmp_path / 'data.db').as_posix()}"
    config = _config(url)
    command.upgrade(config, "0001")
    engine = create_engine(url)
    _load_0001_data(engine)

    command.upgrade(config, "head")

    for table in ("bags", "bag_events", "claims", "notifications", "tickets"):
        assert _count(engine, table) == 0, table
    assert _count(engine, "flights") == 1
    with engine.connect() as connection:
        roles = connection.execute(text("SELECT role FROM users")).scalars().all()
    assert roles == ["agent"]  # passenger accounts are deleted (ADR-0009)
    engine.dispose()


def test_0002_upgrade_replaces_columns_indexes_and_constraints(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'schema.db').as_posix()}"
    command.upgrade(_config(url), "head")
    engine = create_engine(url)

    assert {"ticket_id"} <= _columns(engine, "bags")
    assert _columns(engine, "bags").isdisjoint({"owner_id", "flight_id"})
    assert "ticket_id" in _columns(engine, "claims")
    assert "claimant_id" not in _columns(engine, "claims")
    assert "ticket_id" in _columns(engine, "notifications")
    assert "user_id" not in _columns(engine, "notifications")
    assert _columns(engine, "tickets") == {
        "id",
        "ticket_code",
        "passenger_name",
        "cedula_hash",
        "passport_masked",
        "email",
        "flight_id",
        "created_at",
    }
    assert {"ix_bags_ticket_id", "ix_bags_status"} == _index_names(engine, "bags")
    assert "ix_bags_owner_id" not in _index_names(engine, "bags")
    assert "ix_claims_ticket_id" in _index_names(engine, "claims")
    assert "uq_claims_open_bag_id" in _index_names(engine, "claims")
    assert "ix_notifications_ticket_id_created_at" in _index_names(
        engine, "notifications"
    )
    assert "ix_tickets_flight_id" in _index_names(engine, "tickets")

    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (name, email, password_hash, role)"
                " VALUES ('S', 's@example.com', 'x', 'supervisor')"
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (name, email, password_hash, role)"
                " VALUES ('P', 'p@example.com', 'x', 'passenger')"
            )
        )
    engine.dispose()


def test_0002_keeps_the_partial_unique_index_on_open_claims(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'partial.db').as_posix()}"
    command.upgrade(_config(url), "head")
    engine = create_engine(url)
    with engine.connect() as connection:
        sql = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE name = 'uq_claims_open_bag_id'")
        ).scalar_one()
    assert "WHERE status IN ('abierto', 'en_revision')" in sql
    engine.dispose()


def test_0002_downgrade_restores_the_0001_schema_and_can_upgrade_again(
    tmp_path: Path,
) -> None:
    url = f"sqlite:///{(tmp_path / 'roundtrip.db').as_posix()}"
    config = _config(url)
    command.upgrade(config, "head")
    command.downgrade(config, "0001")
    engine = create_engine(url)

    assert "tickets" not in inspect(engine).get_table_names()
    assert {"owner_id", "flight_id"} <= _columns(engine, "bags")
    assert "ticket_id" not in _columns(engine, "bags")
    assert "claimant_id" in _columns(engine, "claims")
    assert "user_id" in _columns(engine, "notifications")
    assert {"ix_bags_owner_id", "ix_bags_flight_id", "ix_bags_status"} == _index_names(
        engine, "bags"
    )
    assert "ix_claims_claimant_id" in _index_names(engine, "claims")
    assert "uq_claims_open_bag_id" in _index_names(engine, "claims")
    with engine.begin() as connection:  # the passenger role is valid again
        connection.execute(
            text(
                "INSERT INTO users (name, email, password_hash, role)"
                " VALUES ('P', 'p@example.com', 'x', 'passenger')"
            )
        )
    engine.dispose()

    command.upgrade(config, "head")  # deletes the passenger created above
    engine = create_engine(url)
    assert "tickets" in inspect(engine).get_table_names()
    assert _count(engine, "users") == 0
    engine.dispose()


def test_0003_adds_a_nullable_passport_masked_and_can_downgrade(
    tmp_path: Path,
) -> None:
    url = f"sqlite:///{(tmp_path / 'masked.db').as_posix()}"
    config = _config(url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    column = next(
        c
        for c in inspect(engine).get_columns("tickets")
        if c["name"] == "passport_masked"
    )
    assert column["nullable"] is True
    engine.dispose()

    command.downgrade(config, "0002")
    engine = create_engine(url)
    assert "passport_masked" not in _columns(engine, "tickets")
    engine.dispose()


def test_0002_downgrade_empties_operational_tables(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'down_data.db').as_posix()}"
    config = _config(url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    with engine.begin() as connection:
        for statement in (
            "INSERT INTO flights (id, number, origin, destination, departure_at)"
            " VALUES (1, 'CM123', 'PTY', 'MIA', '2026-12-04 10:00:00')",
            "INSERT INTO users (id, name, email, password_hash, role)"
            " VALUES (1, 'Agent', 'agent@example.com', 'x', 'agent')",
            "INSERT INTO tickets (id, ticket_code, passenger_name, cedula_hash,"
            " flight_id) VALUES (1, 'Q4K7MZ', 'Ana', '" + "a" * 64 + "', 1)",
            "INSERT INTO bags (id, tag_code, ticket_id, description)"
            " VALUES (1, 'BT-000001', 1, 'Blue')",
            "INSERT INTO bag_events (id, bag_id, status, location, created_by)"
            " VALUES (1, 1, 'registrado', 'PTY', 1)",
        ):
            connection.execute(text(statement))

    command.downgrade(config, "0001")

    assert _count(engine, "bags") == 0
    assert _count(engine, "bag_events") == 0
    assert _count(engine, "users") == 1  # staff is kept
    assert _count(engine, "flights") == 1
    engine.dispose()
