import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


def test_release_migrations_preserve_existing_retention_and_round_trip_in_isolated_schema(db):
    connection = db.connection()
    schema = "release_test_" + uuid4().hex
    connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    connection.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
    for sql in (
        "CREATE TABLE platform_payments (id integer PRIMARY KEY, amount_minor bigint NOT NULL)",
        "CREATE TABLE session_turns (id integer PRIMARY KEY)",
        "CREATE TABLE company_profiles (id integer PRIMARY KEY, audio_retention_days integer, data_retention_days integer)",
        "INSERT INTO company_profiles VALUES (1, NULL, NULL), (2, 7, 90)",
        "INSERT INTO platform_payments VALUES (1, 100)",
    ):
        connection.execute(text(sql))
    migrations = []
    folder = Path(__file__).resolve().parents[1] / "src/backend/db/migrations/versions"
    for revision in ("e93c1a50d246", "f4b216c08a35"):
        spec = importlib.util.spec_from_file_location(revision, next(folder.glob(f"*_{revision}_*.py")))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        migrations.append(module)
    with Operations.context(MigrationContext.configure(connection)):
        for migration in migrations:
            migration.upgrade()
        assert connection.execute(text("SELECT audio_retention_days, data_retention_days FROM company_profiles ORDER BY id")).all() == [(None, None), (7, 90)]
        assert connection.execute(text("INSERT INTO company_profiles (id) VALUES (3) RETURNING audio_retention_days, data_retention_days")).one() == (30, 365)
        assert connection.execute(text("SELECT refunded_minor, provider_details, adjustments FROM platform_payments")).one() == (0, {}, {})
        for amount in (-1, 101):
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(text("UPDATE platform_payments SET refunded_minor = :amount"), {"amount": amount})
        for migration in reversed(migrations):
            migration.downgrade()
        assert {c["name"] for c in inspect(connection).get_columns("platform_payments", schema=schema)} == {"id", "amount_minor"}
        assert "vision" not in {c["name"] for c in inspect(connection).get_columns("session_turns", schema=schema)}
        assert connection.execute(text("INSERT INTO company_profiles (id) VALUES (4) RETURNING audio_retention_days, data_retention_days")).one() == (None, None)
        for migration in migrations:
            migration.upgrade()
