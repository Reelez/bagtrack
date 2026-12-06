"""Regression for the PostgreSQL-only failure found in the first real deployment.

`bags.flight` and `claims.bag` are eager (`lazy="joined"`), so a plain
`SELECT ... FOR UPDATE` becomes an outer join locked on its nullable side, which
PostgreSQL rejects ("FOR UPDATE cannot be applied to the nullable side of an
outer join"). SQLite ignores FOR UPDATE, so the suite cannot hit it; instead we
compile the statement for the PostgreSQL dialect and require `FOR UPDATE OF`.
"""

from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from app.repositories import bag_repository, claim_repository


def _captured_sql(repository_call) -> str:
    db = MagicMock()
    repository_call(db, 1)
    statement = db.scalar.call_args.args[0]
    return str(statement.compile(dialect=postgresql.dialect()))


def test_claim_row_lock_is_limited_to_the_claims_table():
    sql = _captured_sql(claim_repository.get_for_update)
    assert "FOR UPDATE OF claims" in sql


def test_bag_row_lock_is_limited_to_the_bags_table():
    sql = _captured_sql(bag_repository.get_for_update)
    assert "FOR UPDATE OF bags" in sql
