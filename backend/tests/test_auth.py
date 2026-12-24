"""Automated tests for authentication endpoints, JWT utilities, and dependencies."""

from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone

from fastapi import Depends
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.user import User


def _test_settings() -> Settings:
    """Return isolated test settings without reading real secrets."""
    return Settings(
        app_env="test",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="test-only-jwt-signing-secret-key-32bytes",
        jwt_algorithm="HS256",
        jwt_expire_minutes=60,
        argon2_time_cost=1,
        argon2_memory_cost=1024,
        argon2_parallelism=1,
    )


@pytest.fixture
async def auth_env() -> AsyncGenerator[tuple[TestClient, async_sessionmaker[AsyncSession], Settings], None]:
    """Provide an isolated FastAPI TestClient backed by an in-memory SQLite DB."""
    test_settings = _test_settings()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(User.__table__.create)

    test_app = create_app(test_settings)

    @test_app.get("/api/_test/me")
    async def read_me(current_user: User = Depends(get_current_user)) -> dict[str, str]:
        return {
            "id": str(current_user.id),
            "email": current_user.email,
            "role": current_user.role,
        }

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = override_get_db
    test_app.dependency_overrides[get_settings] = lambda: test_settings

    try:
        with TestClient(test_app) as client:
            yield client, session_factory, test_settings
    finally:
        test_app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.anyio
async def test_signup_hashes_password_assigns_fan_and_returns_safe_user(
    auth_env: tuple[TestClient, async_sessionmaker[AsyncSession], Settings],
) -> None:
    """POST /api/auth/signup creates a fan, hashes password with Argon2id, and omits secrets."""
    client, session_factory, _ = auth_env

    response = client.post(
        "/api/auth/signup",
        json={
            "email": "Fan.One@Example.com",
            "password": "StrongPassword123!",
            "name": "  Aarav Sharma  ",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body.keys()) == {"user"}
    user_data = body["user"]
    assert user_data["email"] == "fan.one@example.com"
    assert user_data["name"] == "Aarav Sharma"
    assert user_data["role"] == "fan"
    assert "id" in user_data
    assert "password" not in user_data
    assert "password_hash" not in user_data

    async with session_factory() as session:
        stored = (await session.execute(select(User).where(User.email == "fan.one@example.com"))).scalar_one()
        assert stored.password_hash != "StrongPassword123!"
        assert stored.password_hash.startswith("$argon2id$")
        assert stored.role == "fan"


@pytest.mark.anyio
async def test_signup_rejects_duplicate_email_with_409(
    auth_env: tuple[TestClient, async_sessionmaker[AsyncSession], Settings],
) -> None:
    """Duplicate email registration (even with different casing) returns HTTP 409."""
    client, _, _ = auth_env
    payload = {
        "email": "dup@example.com",
        "password": "StrongPassword123!",
        "name": "First User",
    }
    first = client.post("/api/auth/signup", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/signup",
        json={
            "email": "DUP@example.com",
            "password": "AnotherPassword123!",
            "name": "Second User",
        },
    )
    assert second.status_code == 409


@pytest.mark.anyio
async def test_signup_cannot_assign_admin_role(
    auth_env: tuple[TestClient, async_sessionmaker[AsyncSession], Settings],
) -> None:
    """Public signup rejects any client-supplied role field with HTTP 422."""
    client, session_factory, _ = auth_env

    response = client.post(
        "/api/auth/signup",
        json={
            "email": "hacker@example.com",
            "password": "StrongPassword123!",
            "name": "Mallory",
            "role": "admin",
        },
    )

    assert response.status_code == 422

    async with session_factory() as session:
        stored = (await session.execute(select(User).where(User.email == "hacker@example.com"))).scalar_one_or_none()
        assert stored is None


@pytest.mark.anyio
async def test_login_success_and_invalid_credentials_rejection(
    auth_env: tuple[TestClient, async_sessionmaker[AsyncSession], Settings],
) -> None:
    """Valid credentials return JWT + safe user; wrong password or unknown email return identical 401."""
    client, _, _ = auth_env

    signup_resp = client.post(
        "/api/auth/signup",
        json={
            "email": "player@example.com",
            "password": "CorrectPassword123!",
            "name": "Virat",
        },
    )
    assert signup_resp.status_code == 201

    login_ok = client.post(
        "/api/auth/login",
        json={"email": "PLAYER@example.com", "password": "CorrectPassword123!"},
    )
    assert login_ok.status_code == 200
    data = login_ok.json()
    assert isinstance(data["token"], str) and len(data["token"]) > 20
    assert data["user"]["email"] == "player@example.com"
    assert data["user"]["role"] == "fan"
    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "player@example.com", "password": "WrongPassword!"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json() == unknown_email.json()


@pytest.mark.anyio
async def test_get_current_user_dependency_accepts_valid_jwt_and_rejects_invalid_or_expired(
    auth_env: tuple[TestClient, async_sessionmaker[AsyncSession], Settings],
) -> None:
    """get_current_user resolves persisted user for valid JWT and returns 401 for missing/invalid/expired tokens."""
    client, _, test_settings = auth_env

    client.post(
        "/api/auth/signup",
        json={
            "email": "authuser@example.com",
            "password": "StrongPassword123!",
            "name": "Rohan",
        },
    )
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "authuser@example.com", "password": "StrongPassword123!"},
    )
    token = login_resp.json()["token"]
    user_id = login_resp.json()["user"]["id"]

    # Valid JWT
    me_ok = client.get("/api/_test/me", headers={"Authorization": f"Bearer {token}"})
    assert me_ok.status_code == 200
    assert me_ok.json() == {"id": user_id, "email": "authuser@example.com", "role": "fan"}

    # Missing token
    assert client.get("/api/_test/me").status_code == 401

    # Malformed token
    assert client.get("/api/_test/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

    # Wrong signature
    bad_sig = jwt.encode(
        {
            "sub": user_id,
            "role": "fan",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        },
        "wrong-secret-key-at-least-32-bytes-long",
        algorithm=test_settings.jwt_algorithm,
    )
    assert client.get("/api/_test/me", headers={"Authorization": f"Bearer {bad_sig}"}).status_code == 401

    # Expired token
    expired = jwt.encode(
        {
            "sub": user_id,
            "role": "fan",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        test_settings.jwt_secret_key,
        algorithm=test_settings.jwt_algorithm,
    )
    assert client.get("/api/_test/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
