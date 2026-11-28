import os
import uuid
from urllib.parse import unquote

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.engine import make_url


TEST_URL_ENV = "CYBERINTELX_TEST_DATABASE_URL"
ACK_ENV = "CYBERINTELX_TEST_DATABASE_ACK"
EXPECTED_ACK = "I_UNDERSTAND_THIS_IS_DISPOSABLE"


def get_test_url():
    raw_url = os.getenv(TEST_URL_ENV)

    if not raw_url:
        pytest.skip(f"{TEST_URL_ENV} is not configured; PostgreSQL test not run.")

    url = make_url(raw_url)

    if url.drivername not in ("postgresql", "postgresql+asyncpg"):
        pytest.fail("Integration test requires PostgreSQL with asyncpg.")

    database_name = unquote(url.database or "").lower()
    acknowledged = os.getenv(ACK_ENV) == EXPECTED_ACK

    if not any(word in database_name for word in ("test", "integration")):
        if not acknowledged:
            pytest.fail(
                "Database name must contain 'test' or 'integration'. "
                "For a separately created disposable Supabase project using "
                "the default 'postgres' database, explicitly set "
                f"{ACK_ENV}={EXPECTED_ACK}."
            )

    return url.set(drivername="postgresql+asyncpg")


def sqlstate_from_exception(exc):
    candidates = [exc.orig]

    while candidates:
        current = candidates.pop()
        if current is None:
            continue

        code = getattr(current, "sqlstate", None)
        if code:
            return code

        candidates.extend([
            getattr(current, "__cause__", None),
            getattr(current, "__context__", None),
        ])

    return None


@pytest.mark.asyncio
async def test_postgres_enforces_campaign_created_by_foreign_key():
    url = get_test_url()
    engine = create_async_engine(url, pool_pre_ping=True, connect_args={"ssl": "require"})

    try:
        async with engine.connect() as connection:
            database_name = (
                await connection.execute(text("SELECT current_database()"))
            ).scalar_one()

            assert database_name == url.database

            revision = (
                await connection.execute(
                    text("SELECT version_num FROM alembic_version")
                )
            ).scalar_one()

            assert revision == "019_campaign_created_by_fk", (
                f"Expected migration 019, found {revision}"
            )

            constraint = (
                await connection.execute(
                    text("""
                        SELECT conname, convalidated,
                               pg_get_constraintdef(oid) AS definition
                        FROM pg_constraint
                        WHERE conrelid = 'public.campaigns'::regclass
                          AND conname = 'campaigns_created_by_fkey'
                          AND contype = 'f'
                    """)
                )
            ).mappings().one_or_none()

            assert constraint is not None, "Campaign creator FK is missing."
            assert constraint["convalidated"] is True
            assert "FOREIGN KEY (created_by) REFERENCES users(id)" in (
                constraint["definition"]
            )

            await connection.rollback()  # End metadata-read transaction
            transaction = await connection.begin()

            try:
                await connection.execute(
                    text("""
                        INSERT INTO public.campaigns
                            (id, name, status, severity, confidence, created_by)
                        VALUES
                            (:id, :name, 'open', 'medium', 0.5, :created_by)
                    """),
                    {
                        "id": uuid.uuid4(),
                        "name": "FK integration test " + str(uuid.uuid4()),
                        "created_by": uuid.uuid4(),
                    },
                )
            except IntegrityError as exc:
                await transaction.rollback()
                assert sqlstate_from_exception(exc) == "23503", (
                    "Insert failed, but not because of a PostgreSQL "
                    "foreign-key violation."
                )
            else:
                await transaction.rollback()
                pytest.fail(
                    "PostgreSQL accepted a campaign with a nonexistent creator."
                )

    finally:
        await engine.dispose()


