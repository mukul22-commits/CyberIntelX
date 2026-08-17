import asyncio
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.security import create_access_token
from backend.app.db.session import Base, get_db
from backend.app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_phase01.db"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
test_session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with test_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def public_headers() -> dict:
    return {}


def officer_token() -> str:
    return create_access_token({"sub": "officer@test.com", "role": "officer"})


def admin_token() -> str:
    return create_access_token({"sub": "admin@test.com", "role": "admin"})


def officer_headers() -> dict:
    return {"Authorization": f"Bearer {officer_token()}"}


def admin_headers() -> dict:
    return {"Authorization": f"Bearer {admin_token()}"}


async def create_test_complaint(client: AsyncClient, **overrides) -> dict:
    payload = {
        "category": "phishing",
        "description": "Test phishing complaint with enough characters for validation purposes.",
        "incident_datetime": "2026-01-15T10:30:00Z",
        "contact_name": "Test Citizen",
        "contact_phone": "+91-9876543210",
        "contact_email": "citizen@test.com",
        "contact_consent": True,
        "suspected_channel": "email",
    }
    payload.update(overrides)
    resp = await client.post(
        "/api/v1/public/complaints", json=payload, headers=public_headers()
    )
    assert resp.status_code == 201
    return resp.json()
