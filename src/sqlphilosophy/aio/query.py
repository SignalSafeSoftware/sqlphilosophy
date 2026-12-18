"""Async StatementQueryBuilder for typed entity-repo reads."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy import func, select, union_all
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.sql import Select
from sqlalchemy.sql.selectable import Subquery

from sqlphilosophy.sorting import ListQuery, OrderByMap, SortConfig
from sqlphilosophy.sql import count_composed_select, row_mapping, row_mapping_opt, rows_mapping
from sqlphilosophy.types import RowMapping, SqlClause, SqlFilter


class _AsyncMappingResult(ABC):
    @abstractmethod
    async def all(self) -> list[RowMapping]:
        raise NotImplementedError

    @abstractmethod
    async def first(self) -> RowMapping | None:
        raise NotImplementedError

    @abstractmethod
    async def one(self) -> RowMapping:
        raise NotImplementedError


class _AsyncScalarResult[T: DeclarativeBase](ABC):
    @abstractmethod
    async def all(self) -> list[T]:
        raise NotImplementedError

    @abstractmethod
    async def first(self) -> T | None:
        raise NotImplementedError


class AsyncStatementQueryBuilder[T: DeclarativeBase](ABC):
    """Fluent multi-clause async read builder (joins, filters, mappings)."""

    @abstractmethod
    def select_entity(self) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def select_table(self) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def select_columns(self, *columns: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def select_from(self, from_clause: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def join(
        self,
        target: SqlClause,
        onclause: SqlClause | None = None,
        *,
        isouter: bool = False,
    ) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def outerjoin(
        self,
        target: SqlClause,
        onclause: SqlClause | None = None,
    ) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def where(self, *criteria: SqlFilter) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def filter_by(self, **kwargs: Any) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def distinct(self, *columns: SqlClause) -> AsyncStatementQueryBuilder[T]:
        """Apply row-level ``SELECT DISTINCT`` or PostgreSQL ``DISTINCT ON``.

        With no ``columns``, applies portable row-level ``SELECT DISTINCT``.
        With one or more ``columns``, delegates to SQLAlchemy's PostgreSQL
        ``DISTINCT ON`` semantics, which is not supported on all dialects.
        """
        raise NotImplementedError

    @abstractmethod
    def group_by(self, *clauses: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def correlate(self, *from_clauses: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def correlate_except(self, *from_clauses: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def as_lateral(self, name: str) -> SqlClause:
        raise NotImplementedError

    @abstractmethod
    def as_cte(self, name: str) -> SqlClause:
        raise NotImplementedError

    def as_subquery(self, name: str | None = None) -> Subquery:
        """Snapshot this composed selection for another repository-owned builder."""
        raise NotImplementedError

    def union_all[Other: DeclarativeBase](
        self, *others: AsyncStatementQueryBuilder[Other]
    ) -> AsyncStatementQueryBuilder[T]:
        """Compose same-session, equally shaped selections without changing either arm."""
        raise NotImplementedError

    @abstractmethod
    def order_by(self, *clauses: SqlClause) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def apply_sort(
        self,
        sort: SortConfig,
        order_by: OrderByMap | None = None,
    ) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def limit(self, limit: int) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def offset(self, offset: int) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    def with_for_update(
        self,
        *,
        of: SqlClause | None = None,
        skip_locked: bool = False,
    ) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    async def count(self) -> int:
        raise NotImplementedError

    @abstractmethod
    async def count_distinct(self, *columns: SqlClause) -> int:
        raise NotImplementedError

    @abstractmethod
    def with_params(self, params: RowMapping) -> AsyncStatementQueryBuilder[T]:
        raise NotImplementedError

    @abstractmethod
    async def scalar(self) -> Any | None:
        """Return the first column of the first row, or ``None`` when no row matches."""
        raise NotImplementedError

    @abstractmethod
    async def scalar_one(self) -> Any:
        """Return exactly one scalar value; raise when zero or multiple rows match."""
        raise NotImplementedError

    @abstractmethod
    def mappings(self) -> _AsyncMappingResult:
        raise NotImplementedError

    @abstractmethod
    async def fetch_page(
        self,
        list_query: ListQuery,
        *,
        sort: SortConfig | None = None,
    ) -> tuple[list[RowMapping], int]:
        """Count matching rows, then return one page of row mappings."""

    @abstractmethod
    def scalars(self) -> _AsyncScalarResult[T]:
        raise NotImplementedError

    @abstractmethod
    def build_select(self) -> Select[object, *tuple[object, ...]]:
        """Return the composed SELECT (debug/logging only; execute via builder methods)."""


class _AsyncSqlAlchemyMappingResult(_AsyncMappingResult):
    def __init__(
        self,
        session: AsyncSession,
        stmt: Select[Any],
        params: RowMapping | None = None,
    ) -> None:
        self._session = session
        self._stmt = stmt
        self._params = params or {}

    async def all(self) -> list[RowMapping]:
        result = await self._session.execute(self._stmt, cast(Mapping[str, Any], self._params))
        mapped = result.mappings()
        rows = mapped.all() if hasattr(mapped, "all") else mapped
        return rows_mapping(rows)

    async def first(self) -> RowMapping | None:
        result = await self._session.execute(self._stmt.limit(1), cast(Mapping[str, Any], self._params))
        row = result.mappings().first()
        return row_mapping_opt(row)

    async def one(self) -> RowMapping:
        result = await self._session.execute(self._stmt, cast(Mapping[str, Any], self._params))
        row = result.mappings().one()
        return row_mapping(row)


class _AsyncSqlAlchemyScalarResult[T: DeclarativeBase](_AsyncScalarResult[T]):
    def __init__(
        self,
        session: AsyncSession,
        stmt: Select[Any],
        params: RowMapping | None = None,
    ) -> None:
        self._session = session
        self._stmt = stmt
        self._params = params or {}

    async def all(self) -> list[T]:
        result = await self._session.scalars(self._stmt, cast(Mapping[str, Any], self._params))
        return list(result.all())

    async def first(self) -> T | None:
        result = await self._session.scalars(self._stmt.limit(1), cast(Mapping[str, Any], self._params))
        return result.first()


class AsyncSqlAlchemyStatementBuilder[T: DeclarativeBase](AsyncStatementQueryBuilder[T]):
    def __init__(self, session: AsyncSession, entity_class: type[T]) -> None:
        self._session = session
        self._entity_class = entity_class
        self._stmt: Select[Any] = select(entity_class)
        self._params: RowMapping = {}

    def _copy(self) -> AsyncSqlAlchemyStatementBuilder[T]:
        """Return a builder snapshot for terminal helpers that must not mutate ``self``."""
        cloned = AsyncSqlAlchemyStatementBuilder.__new__(type(self))
        cloned._session = self._session
        cloned._entity_class = self._entity_class
        cloned._stmt = self._stmt
        cloned._params = dict(self._params)
        return cloned

    def select_entity(self) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = select(self._entity_class)
        return self

    def select_table(self) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = select(self._entity_class.__table__)
        return self

    def select_columns(self, *columns: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = select(*columns)
        return self

    def select_from(self, from_clause: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.select_from(from_clause)
        return self

    def join(
        self,
        target: SqlClause,
        onclause: SqlClause | None = None,
        *,
        isouter: bool = False,
    ) -> AsyncSqlAlchemyStatementBuilder[T]:
        if onclause is not None:
            self._stmt = self._stmt.join(target, onclause, isouter=isouter)
        else:
            self._stmt = self._stmt.join(target, isouter=isouter)
        return self

    def outerjoin(
        self,
        target: SqlClause,
        onclause: SqlClause | None = None,
    ) -> AsyncSqlAlchemyStatementBuilder[T]:
        if onclause is not None:
            self._stmt = self._stmt.outerjoin(target, onclause)
        else:
            self._stmt = self._stmt.outerjoin(target)
        return self

    def where(self, *criteria: SqlFilter) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.where(*criteria)
        return self

    def filter_by(self, **kwargs: Any) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.filter_by(**kwargs)
        return self

    def distinct(self, *columns: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        """Apply row-level ``SELECT DISTINCT`` or PostgreSQL ``DISTINCT ON``.

        With no ``columns``, applies portable row-level ``SELECT DISTINCT``.
        With one or more ``columns``, delegates to SQLAlchemy's PostgreSQL
        ``DISTINCT ON`` semantics, which is not supported on all dialects.
        """
        self._stmt = self._stmt.ext(distinct_on(*columns)) if columns else self._stmt.distinct()
        return self

    def group_by(self, *clauses: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.group_by(*clauses)
        return self

    def correlate(self, *from_clauses: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.correlate(*from_clauses)
        return self

    def correlate_except(self, *from_clauses: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.correlate_except(*from_clauses)
        return self

    def as_lateral(self, name: str) -> SqlClause:
        return self._stmt.lateral(name)

    def as_cte(self, name: str) -> SqlClause:
        return self._stmt.cte(name)

    def as_subquery(self, name: str | None = None) -> Subquery:
        return self._stmt.params(**self._params).subquery(name)

    def union_all[Other: DeclarativeBase](
        self, *others: AsyncStatementQueryBuilder[Other]
    ) -> AsyncSqlAlchemyStatementBuilder[T]:
        if not others:
            raise ValueError("Union composition requires another selection")
        statements = [self._stmt]
        params = dict(self._params)
        for other in others:
            if not isinstance(other, AsyncSqlAlchemyStatementBuilder) or other._session is not self._session:
                raise ValueError("Union composition requires builders sharing the same session")
            if len(other._stmt.selected_columns) != len(self._stmt.selected_columns):
                raise ValueError("Union selections require the same number of columns")
            if any(key in params and params[key] != value for key, value in other._params.items()):
                raise ValueError("Union selections have conflicting bound parameters")
            params.update(other._params)
            statements.append(other._stmt)
        rows = union_all(*statements).subquery()
        composed = self._copy()
        composed._stmt = select(rows)
        composed._params = params
        return composed

    def order_by(self, *clauses: SqlClause) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._stmt = self._stmt.order_by(*clauses)
        return self

    def apply_sort(
        self,
        sort: SortConfig,
        order_by: OrderByMap | None = None,
    ) -> AsyncSqlAlchemyStatementBuilder[T]:
        return self.order_by(*sort.order_clauses(order_by))

    def limit(self, limit: int) -> AsyncSqlAlchemyStatementBuilder[T]:
        if limit < 0:
            raise ValueError("limit must be >= 0")
        self._stmt = self._stmt.limit(limit)
        return self

    def offset(self, offset: int) -> AsyncSqlAlchemyStatementBuilder[T]:
        if offset < 0:
            raise ValueError("offset must be >= 0")
        self._stmt = self._stmt.offset(offset)
        return self

    def with_for_update(
        self,
        *,
        of: SqlClause | None = None,
        skip_locked: bool = False,
    ) -> AsyncSqlAlchemyStatementBuilder[T]:
        if of is not None:
            self._stmt = self._stmt.with_for_update(of=of, skip_locked=skip_locked)
        else:
            self._stmt = self._stmt.with_for_update(skip_locked=skip_locked)
        return self

    def with_params(self, params: RowMapping) -> AsyncSqlAlchemyStatementBuilder[T]:
        self._params = {**self._params, **params}
        return self

    async def count(self) -> int:
        count_stmt = count_composed_select(self._stmt)
        result = await self._session.execute(count_stmt, cast(Mapping[str, Any], self._params))
        return int(result.scalar_one() or 0)

    async def count_distinct(self, *columns: SqlClause) -> int:
        count_stmt = select(func.count(func.distinct(*columns)))
        count_stmt = count_stmt.select_from(*self._stmt.get_final_froms())
        if self._stmt.whereclause is not None:
            count_stmt = count_stmt.where(self._stmt.whereclause)
        result = await self._session.execute(count_stmt, cast(Mapping[str, Any], self._params))
        return int(result.scalar_one() or 0)

    async def scalar(self) -> Any | None:
        """Return the first column of the first row, or ``None`` when no row matches.

        Raises ``MultipleResultsFound`` when more than one row is returned.
        """
        result = await self._session.execute(self._stmt, cast(Mapping[str, Any], self._params))
        return result.scalar_one_or_none()

    async def scalar_one(self) -> Any:
        """Return exactly one scalar value; raise when zero or multiple rows match."""
        result = await self._session.execute(self._stmt, cast(Mapping[str, Any], self._params))
        return result.scalar_one()

    def mappings(self) -> _AsyncSqlAlchemyMappingResult:
        return _AsyncSqlAlchemyMappingResult(self._session, self._stmt, self._params)

    async def fetch_page(
        self,
        list_query: ListQuery,
        *,
        sort: SortConfig | None = None,
    ) -> tuple[list[RowMapping], int]:
        if list_query.limit < 0:
            raise ValueError("limit must be >= 0")
        if list_query.offset < 0:
            raise ValueError("offset must be >= 0")
        builder = self._copy()
        if sort is not None:
            builder.apply_sort(sort, list_query.order_by)
        total = await builder.count()
        rows = await builder.limit(list_query.limit).offset(list_query.offset).mappings().all()
        return rows, total

    def scalars(self) -> _AsyncSqlAlchemyScalarResult[T]:
        return _AsyncSqlAlchemyScalarResult(self._session, self._stmt, self._params)

    def build_select(self) -> Select[object, *tuple[object, ...]]:
        return cast(Select[object, *tuple[object, ...]], self._stmt)
