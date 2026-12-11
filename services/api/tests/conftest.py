import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_session
from app.main import app


@pytest.fixture
async def test_session() -> AsyncGenerator[AsyncSession, None]:
    test_database_url = os.getenv("TEST_DATABASE_URL")
    if os.getenv("CI") and (
        not test_database_url or not test_database_url.startswith("postgresql+")
    ):
        raise RuntimeError("CI tests must use the configured PostgreSQL test database.")
    if test_database_url:
        database_url = test_database_url
    else:
        database_url = "sqlite+aiosqlite:///:memory:"

    engine = (
        create_async_engine(
            database_url,
            pool_pre_ping=True,
            poolclass=StaticPool,
        )
        if database_url.startswith("sqlite")
        else create_async_engine(database_url, pool_pre_ping=True)
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def client(test_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    assert test_session.bind is not None
    factory = async_sessionmaker(test_session.bind, expire_on_commit=False)

    async def override_session() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client
    app.dependency_overrides.clear()
