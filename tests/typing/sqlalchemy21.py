"""Static consumer regressions for SQLAlchemy 2.1's variadic Select rows."""

from collections.abc import Sequence
from typing import assert_type

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from sqlphilosophy.aio.protocols import AsyncBaseRepositoryProtocol, AsyncRepositoryFactory
from sqlphilosophy.aio.query import AsyncStatementQueryBuilder
from sqlphilosophy.aio.repository import AsyncBaseRepository
from sqlphilosophy.sync.protocols import BaseRepositoryProtocol, RepositoryFactory
from sqlphilosophy.sync.query import StatementQueryBuilder
from sqlphilosophy.sync.repository import BaseRepository
from sqlphilosophy.types import SqlSelect


class Model(DeclarativeBase):
    __tablename__ = "typing_model"
    id: Mapped[int] = mapped_column(primary_key=True)


def sync_contract(repository: BaseRepository[Model, RepositoryFactory]) -> None:
    assert_type(repository.get_by_id(1), Model | None)
    assert_type(repository.get_many([1]), Sequence[Model])
    statement = repository.statement().build_select()
    assert_type(statement, SqlSelect)


async def async_contract(repository: AsyncBaseRepository[Model, AsyncRepositoryFactory]) -> None:
    assert_type(await repository.get_by_id(1), Model | None)
    assert_type(await repository.get_many([1]), Sequence[Model])
    statement = repository.statement().build_select()
    assert_type(statement, SqlSelect)


def sync_factory_contract(factory: RepositoryFactory, model: Model) -> None:
    assert_type(factory.create_statement(Model), StatementQueryBuilder[Model])
    assert_type(
        factory.get_repository(BaseRepository[Model, RepositoryFactory]), BaseRepository[Model, RepositoryFactory]
    )
    repository = factory.repository(Model)
    assert_type(repository, BaseRepositoryProtocol[Model, RepositoryFactory])
    assert_type(repository.get(1), Model)
    assert_type(repository.filter(id=1), Sequence[Model])
    assert_type(repository.create(id=1), Model)
    assert_type(repository.add(model), Model)


async def async_factory_contract(factory: AsyncRepositoryFactory, model: Model) -> None:
    assert_type(factory.create_statement(Model), AsyncStatementQueryBuilder[Model])
    assert_type(
        factory.get_repository(AsyncBaseRepository[Model, AsyncRepositoryFactory]),
        AsyncBaseRepository[Model, AsyncRepositoryFactory],
    )
    repository = factory.repository(Model)
    assert_type(repository, AsyncBaseRepositoryProtocol[Model, AsyncRepositoryFactory])
    assert_type(await repository.get(1), Model)
    assert_type(await repository.filter(id=1), Sequence[Model])
    assert_type(await repository.create(id=1), Model)
    assert_type(await repository.add(model), Model)
