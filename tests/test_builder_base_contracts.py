"""Base builders fail explicitly when an implementation delegates an abstract method."""

from __future__ import annotations

import inspect

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from conftest import Widget
from sqlphilosophy.aio.query import (
    AsyncSqlAlchemyStatementBuilder,
    AsyncStatementQueryBuilder,
    _AsyncMappingResult,
    _AsyncScalarResult,
)
from sqlphilosophy.sorting import SortConfig, SortSpec
from sqlphilosophy.sync.query import (
    SqlAlchemyStatementBuilder,
    StatementQueryBuilder,
    _MappingResult,
    _ScalarResult,
)
from sqlphilosophy.sync.read_repository import ReadRepositoryFactory

BUILDER_METHODS = [
    ("select_entity", ()),
    ("select_table", ()),
    ("select_columns", (Widget.id,)),
    ("select_from", (Widget,)),
    ("join", (Widget,)),
    ("outerjoin", (Widget,)),
    ("where", (Widget.id == 1,)),
    ("filter_by", ()),
    ("distinct", ()),
    ("group_by", (Widget.id,)),
    ("correlate", (Widget,)),
    ("correlate_except", (Widget,)),
    ("as_lateral", ("widgets",)),
    ("as_cte", ("widgets",)),
    ("order_by", (Widget.id,)),
    (
        "apply_sort",
        (SortConfig(default=SortSpec("id", "asc"), columns={"id": {"asc": Widget.id, "desc": Widget.id.desc()}}),),
    ),
    ("limit", (1,)),
    ("offset", (0,)),
    ("with_for_update", ()),
    ("count", ()),
    ("count_distinct", (Widget.id,)),
    ("with_params", ({"identity": 1},)),
    ("scalar", ()),
    ("scalar_one", ()),
    ("mappings", ()),
    ("scalars", ()),
]


@pytest.mark.parametrize(("method_name", "arguments"), BUILDER_METHODS)
def test_sync_abstract_builder_fallback_rejects_unimplemented_operation(
    sync_session: Session, method_name: str, arguments: tuple[object, ...]
) -> None:
    builder = SqlAlchemyStatementBuilder(sync_session, Widget)
    fallback = getattr(StatementQueryBuilder, method_name)
    assert fallback.__isabstractmethod__ is True
    with pytest.raises(NotImplementedError):
        fallback(builder, *arguments)


@pytest.mark.parametrize(("method_name", "arguments"), BUILDER_METHODS)
async def test_async_abstract_builder_fallback_rejects_unimplemented_operation(
    async_session: AsyncSession, method_name: str, arguments: tuple[object, ...]
) -> None:
    builder = AsyncSqlAlchemyStatementBuilder(async_session, Widget)
    fallback = getattr(AsyncStatementQueryBuilder, method_name)
    assert fallback.__isabstractmethod__ is True
    if inspect.iscoroutinefunction(fallback):
        with pytest.raises(NotImplementedError):
            await fallback(builder, *arguments)
    else:
        with pytest.raises(NotImplementedError):
            fallback(builder, *arguments)


@pytest.mark.parametrize(
    ("result_type", "method_name"),
    [
        (_MappingResult, "all"),
        (_MappingResult, "first"),
        (_MappingResult, "one"),
        (_ScalarResult, "all"),
        (_ScalarResult, "first"),
    ],
)
def test_sync_abstract_result_rejects_unimplemented_fetch(
    sync_session: Session, result_type: type, method_name: str
) -> None:
    builder = SqlAlchemyStatementBuilder(sync_session, Widget)
    result = builder.mappings() if result_type is _MappingResult else builder.scalars()
    with pytest.raises(NotImplementedError):
        getattr(result_type, method_name)(result)


@pytest.mark.parametrize(
    ("result_type", "method_name"),
    [
        (_AsyncMappingResult, "all"),
        (_AsyncMappingResult, "first"),
        (_AsyncMappingResult, "one"),
        (_AsyncScalarResult, "all"),
        (_AsyncScalarResult, "first"),
    ],
)
async def test_async_abstract_result_rejects_unimplemented_fetch(
    async_session: AsyncSession, result_type: type, method_name: str
) -> None:
    builder = AsyncSqlAlchemyStatementBuilder(async_session, Widget)
    result = builder.mappings() if result_type is _AsyncMappingResult else builder.scalars()
    with pytest.raises(NotImplementedError):
        await getattr(result_type, method_name)(result)


def test_read_factory_base_lookup_has_no_silent_fallback() -> None:
    with pytest.raises(NotImplementedError):
        ReadRepositoryFactory.get_repository(None, object)
