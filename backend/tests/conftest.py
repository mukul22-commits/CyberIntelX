import asyncio
import os
import tempfile
from typing import AsyncGenerator

_test_dir = tempfile.mkdtemp(prefix="cix_testdb_")
_TEST_DB_PATH = _test_dir.replace(chr(92), "/")

os.environ.setdefault("ENV", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-32chars-minimum")
os.environ.setdefault("AUTH_RATE_LIMIT", "100000/minute")
os.environ.setdefault("PUBLIC_RATE_LIMIT", "100000/minute")
os.environ.setdefault("OFFICER_RATE_LIMIT", "100000/minute")
os.environ.setdefault("ADMIN_RATE_LIMIT", "100000/minute")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_TEST_DB_PATH}/test.db")
os.environ.setdefault("DATABASE_URL_SYNC", f"sqlite:///{_TEST_DB_PATH}/test.db")
os.environ.setdefault("DB_SSL", "disable")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.config import get_settings
from backend.app.core.security import create_access_token
from backend.app.db.session import Base, get_db
from backend.app.main import app
from backend.app.models.enums import UserRole
from backend.app.services.auth import AuthService

get_settings().EVIDENCE_DIR = tempfile.mkdtemp(prefix="cix_evidence_")
get_settings().REPORT_DIR = tempfile.mkdtemp(prefix="cix_reports_")

TEST_DATABASE_URL = f"sqlite+aiosqlite:///{_TEST_DB_PATH}/test.db"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    poolclass=StaticPool,
    connect_args={"check_same_thread": False},
)
test_session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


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
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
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


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with test_session_factory() as session:
        yield session


async def create_test_user(db: AsyncSession, **overrides) -> dict:
    """Create a real user row and return its login credentials."""
    email = overrides.pop("email", "officer@test.com")
    password = overrides.pop("password", "StrongPassword123!")
    role = overrides.pop("role", UserRole.OFFICER)
    if isinstance(role, str):
        role = UserRole(role)

    service = AuthService(db)
    user = await service.create_user(
        email=email,
        full_name=overrides.pop("full_name", "Test Officer"),
        password=password,
        role=role,
    )
    await db.commit()
    return {"email": email, "password": password, "user": user}


async def login_as(client: AsyncClient, email: str, password: str) -> dict:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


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
