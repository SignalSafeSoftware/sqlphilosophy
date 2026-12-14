"""Exercise the documented SQLite examples and their optional factory contracts."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest
from docs.examples import typed_repository_async as asynchronous
from docs.examples import typed_repository_sync as synchronous
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session

EXAMPLES = Path(__file__).resolve().parents[1] / "docs" / "examples"


def test_sync_example_runs_as_documented(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_path(str(EXAMPLES / "typed_repository_sync.py"), run_name="__main__")
    assert "typed_repository_sync ok (sqlphilosophy " in capsys.readouterr().out


def test_async_example_runs_as_documented(capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_path(str(EXAMPLES / "typed_repository_async.py"), run_name="__main__")
    assert "typed_repository_async ok (sqlphilosophy " in capsys.readouterr().out


def test_sync_example_factory_and_unfiltered_orders() -> None:
    engine = create_engine("sqlite:///:memory:")
    synchronous.Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            factory = synchronous.SessionRepositoryFactory(session)
            company = factory.companies().create(name="Example", slug="example")
            session.flush()
            user = factory.users().create(username="example", email="example@test.invalid", company_id=company.id)
            session.flush()
            factory.orders().create(user_id=user.id, total=1.0, status="pending")
            factory.orders().create(user_id=user.id, total=2.0, status="complete")
            session.flush()
            assert factory.orders().count_for_user(user.id) == 2
            assert factory.users()._app_factory() is factory
            assert factory.companies()._app_factory() is factory
            assert factory.create_statement(synchronous.User).scalars().all() == [user]
            for repository_type in (synchronous.UserRepository, synchronous.CompanyRepository):
                repository = repository_type(session, None)
                with pytest.raises(RuntimeError, match="AppRepositoryFactory is required"):
                    repository._app_factory()
    finally:
        engine.dispose()


async def test_async_example_factory_and_unfiltered_orders() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(asynchronous.Base.metadata.create_all)
        async with AsyncSession(engine) as session:
            factory = asynchronous.AsyncSessionRepositoryFactory(session)
            company = await factory.companies().create(name="Example", slug="example")
            await session.flush()
            user = await factory.users().create(username="example", email="example@test.invalid", company_id=company.id)
            await session.flush()
            await factory.orders().create(user_id=user.id, total=1.0, status="pending")
            await factory.orders().create(user_id=user.id, total=2.0, status="complete")
            await session.flush()
            assert await factory.orders().count_for_user(user.id) == 2
            assert factory.users()._app_factory() is factory
            assert factory.companies()._app_factory() is factory
            assert await factory.create_statement(asynchronous.User).scalars().all() == [user]
            for repository_type in (asynchronous.UserRepository, asynchronous.CompanyRepository):
                repository = repository_type(session, None)
                with pytest.raises(RuntimeError, match="AppRepositoryFactory is required"):
                    repository._app_factory()
    finally:
        await engine.dispose()
