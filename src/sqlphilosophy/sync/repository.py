"""Generic session-bound repository for ORM CRUD."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any, SupportsInt, cast

from servicephilosophy import ServiceRepository
from sqlalchemy import delete, func, select, update
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.engine import ScalarResult
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.orm.interfaces import LoaderOption
from sqlalchemy.sql import Select, SQLColumnExpression

from sqlphilosophy._repository_shared import (
    bulk_update_allowed,
    criteria_delete_allowed,
    extract_primary_keys,
    lookup_not_found_message,
    require_batch_size,
    require_lookup_inputs,
    require_page_and_limit,
    require_single_column_primary_key,
)
from sqlphilosophy.query_selection import QuerySelection
from sqlphilosophy.sorting import ListQuery, SortConfig
from sqlphilosophy.sql import apply_mappings_page, delete_by_ids_model, partial_update_model, rows_mapping
from sqlphilosophy.sync.protocols import RepositoryFactory
from sqlphilosophy.sync.query import SqlAlchemyStatementBuilder, StatementQueryBuilder
from sqlphilosophy.types import (
    IdList,
    PrimaryKey,
    RowMapping,
    RowValue,
    SqlBindParams,
    SqlFilter,
    SqlSelect,
    cursor_rowcount,
)

LoadRelations = Sequence[LoaderOption]


class BaseRepository[T: DeclarativeBase, U: RepositoryFactory](ServiceRepository[U]):
    """Sync session-scoped CRUD helpers for a single mapped model."""

    def __init__(
        self,
        model: type[T],
        session: Session,
        factory: U | None = None,
    ) -> None:
        super().__init__(factory)
        self.model = model
        self._session = session
        self._pk_column = require_single_column_primary_key(model, self.inspect_model(model))

    @property
    def session(self) -> Session:
        """Caller-owned session; exposed for composition ownership checks."""
        return self._session

    @classmethod
    def inspect_model(cls, model: type[DeclarativeBase]) -> Any:
        """Return SQLAlchemy ORM mapper inspection for ``model``."""
        return sa_inspect(model)

    def inspect(self) -> Any:
        """Return SQLAlchemy ORM mapper inspection for this repository's model."""
        return self.inspect_model(self.model)

    def list_table_names(self) -> frozenset[str]:
        """Return visible table names on the session connection."""
        return frozenset(sa_inspect(self._session.connection()).get_table_names())

    def has_table(self, table_name: str) -> bool:
        """True when ``table_name`` exists on the session connection."""
        return table_name in self.list_table_names()

    def _apply_load_relations(self, stmt: Select[T], load_relations: LoadRelations | None) -> Select[T]:
        if load_relations:
            return stmt.options(*load_relations)
        return stmt

    def _scalar_result(self, stmt: Select[T], *, unique: bool = False) -> ScalarResult[T]:
        if unique:
            return self._session.scalars(stmt).unique()
        return self._session.scalars(stmt)

    def fetch_statement_mappings(self, stmt: Any, params: RowMapping | None = None) -> list[RowMapping]:
        """Execute ``stmt`` and return all rows as mappings."""
        mapped = self._session.execute(stmt, params or {}).mappings()
        rows = mapped.all() if hasattr(mapped, "all") else mapped
        return rows_mapping(rows)

    def scalar_count(self, stmt: SqlSelect, params: SqlBindParams | None = None) -> int:
        """Execute a scalar count/select statement and return ``int``."""
        return int(cast("SupportsInt", self._session.execute(stmt, params or {}).scalar_one()))

    def iter_mappings(self, stmt: SqlSelect, params: SqlBindParams | None = None) -> Iterator[RowMapping]:
        """Yield each result row as a plain ``dict``."""
        for row in self._session.execute(stmt, params or {}).mappings():
            yield dict(row)

    def fetch_mapping_first(self, stmt: SqlSelect, params: SqlBindParams | None = None) -> RowMapping | None:
        """Execute ``stmt`` and return the first row as a mapping, or ``None``."""
        row = self._session.execute(stmt, params or {}).mappings().first()
        return dict(row) if row is not None else None

    def fetch_mapping_one(self, stmt: SqlSelect, params: SqlBindParams | None = None) -> RowMapping:
        """Execute ``stmt`` and return exactly one row as a mapping."""
        return dict(self._session.execute(stmt, params or {}).mappings().one())

    def fetch_mappings_page(
        self,
        stmt: Any,
        *,
        limit: int,
        offset: int,
        params: RowMapping | None = None,
    ) -> list[RowMapping]:
        """Execute ``stmt`` with limit/offset; return normalized row mappings."""
        return apply_mappings_page(
            self._session,
            stmt,
            limit=limit,
            offset=offset,
            params=params,
        )

    def fetch_sorted_mappings(
        self,
        stmt: Any,
        *,
        list_query: ListQuery,
        params: RowMapping | None = None,
        sort: SortConfig | None = None,
    ) -> list[RowMapping]:
        """Apply optional sort, then return one page of row mappings."""
        if sort is not None:
            stmt = stmt.order_by(*sort.order_clauses(list_query.order_by))
        return self.fetch_mappings_page(
            stmt,
            limit=list_query.limit,
            offset=list_query.offset,
            params=params,
        )

    def get_by_id(self, obj_id: PrimaryKey, load_relations: LoadRelations | None = None) -> T | None:
        """Fetch a single record by primary key with optional eager loading."""
        stmt = select(self.model).where(self._pk_column == obj_id)
        stmt = self._apply_load_relations(stmt, load_relations)
        return self._session.scalar(stmt)

    def exists(self, obj_id: PrimaryKey) -> bool:
        """True when a row exists for the primary key."""
        return self.get_by_id(obj_id) is not None

    def exists_where(self, **filters: RowValue) -> bool:
        """True when at least one row matches optional equality filters."""
        return self.count(**filters) > 0

    def count(self, **filters: RowValue) -> int:
        """Count rows matching optional equality filters."""
        stmt = select(func.count()).select_from(self.model)
        if filters:
            stmt = stmt.filter_by(**filters)
        return int(self._session.scalar(stmt) or 0)

    def first(self, load_relations: LoadRelations | None = None, **filters: RowValue) -> T | None:
        """Return the first row matching filters, with optional eager loading."""
        stmt = select(self.model).filter_by(**filters).limit(1)
        stmt = self._apply_load_relations(stmt, load_relations)
        return self._session.scalar(stmt)

    def get(self, obj_id: PrimaryKey, load_relations: LoadRelations | None = None) -> T:
        """Fetch a single record by primary key; raise if missing."""
        obj = self.get_by_id(obj_id, load_relations=load_relations)
        if obj is None:
            raise LookupError(lookup_not_found_message(self.model, obj_id))
        return obj

    def get_many(self, ids: Sequence[PrimaryKey], load_relations: LoadRelations | None = None) -> Sequence[T]:
        """Fetch multiple records by primary key."""
        if not ids:
            return []
        stmt = select(self.model).where(self._pk_column.in_(ids))
        stmt = self._apply_load_relations(stmt, load_relations)
        return self._scalar_result(stmt, unique=load_relations is not None).all()

    def filter(
        self,
        *,
        page: int = 1,
        limit: int | None = None,
        load_relations: LoadRelations | None = None,
        **filters: RowValue,
    ) -> Sequence[T]:
        """Return rows matching optional equality filters, optionally paginated."""
        require_page_and_limit(page=page, limit=limit)
        stmt = select(self.model).filter_by(**filters).order_by(self._pk_column)
        if limit is not None:
            stmt = stmt.limit(limit).offset((page - 1) * limit)
        stmt = self._apply_load_relations(stmt, load_relations)
        return self._scalar_result(stmt, unique=load_relations is not None).all()

    def get_all(
        self,
        *,
        page: int = 1,
        limit: int | None = None,
        load_relations: LoadRelations | None = None,
    ) -> Sequence[T]:
        """Fetch records for this model type, optionally paginated by ``page`` and ``limit``."""
        require_page_and_limit(page=page, limit=limit)
        statement = select(self.model).order_by(self._pk_column)
        if limit is not None:
            statement = statement.limit(limit).offset((page - 1) * limit)
        statement = self._apply_load_relations(statement, load_relations)
        return self._scalar_result(statement, unique=load_relations is not None).all()

    def get_with_join(
        self,
        target_model: type[Any],
        *filter_expressions: Any,
        join_on: Any = None,
    ) -> Sequence[tuple[T, Any]]:
        """Explicit INNER JOIN returning ``(base_row, target_row)`` tuples."""
        stmt = select(self.model, target_model)
        if join_on is not None:  # noqa: SIM108
            stmt = stmt.join(target_model, join_on)
        else:
            stmt = stmt.join(target_model)
        if filter_expressions:
            stmt = stmt.where(*filter_expressions)
        return cast(Sequence[tuple[T, Any]], self._session.execute(stmt).all())

    def create(self, **fields: object) -> T:
        """Construct, stage, and flush a new instance."""
        return self.add(self.model(**fields))

    def get_or_create(
        self,
        *,
        defaults: RowMapping | None = None,
        **lookup: RowValue,
    ) -> tuple[T, bool]:
        """Return ``(instance, created)`` for equality ``lookup`` filters."""
        existing = self.first(load_relations=None, **lookup)
        if existing is not None:
            return existing, False
        payload: RowMapping = {**(defaults or {}), **lookup}
        return self.create(**payload), True

    def add(self, obj: T) -> T:
        """Stage a new instance; caller commits in the orchestration layer."""
        self._session.add(obj)
        self._session.flush()
        return obj

    def update_partial(
        self,
        obj_id: PrimaryKey,
        fields: RowMapping,
        writable: frozenset[str],
        *,
        touch_updated_on: bool = False,
    ) -> int:
        """Apply a partial update; returns affected row count (0 if none)."""
        return partial_update_model(
            self._session,
            self.model,
            obj_id,
            fields,
            writable,
            pk_attr=self._pk_column.key,
            touch_updated_on=touch_updated_on,
        )

    def update_where(
        self,
        *,
        criteria: Sequence[SqlFilter],
        values: RowMapping,
        params: RowMapping | None = None,
    ) -> int:
        """Bulk UPDATE rows matching ``criteria``; returns affected row count."""
        if not bulk_update_allowed(values):
            return 0
        stmt = update(self.model).where(*criteria).values(**values)
        result = self._session.execute(stmt, dict(params) if params is not None else {})
        return cursor_rowcount(result)

    def delete_where(
        self,
        *,
        criteria: Sequence[SqlFilter],
        params: RowMapping | None = None,
    ) -> int:
        """Delete rows matching ``criteria`` via PK lookup + ``delete_many``."""
        if not criteria_delete_allowed(criteria):
            return 0
        pk_key = self._pk_column.key
        builder = self.statement().select_columns(self._pk_column).where(*criteria)
        if params:
            builder = builder.with_params(dict(params))
        rows = builder.mappings().all()
        ids = extract_primary_keys(rows, pk_key)
        return self.delete_many(ids)

    def remove(self, obj_id: PrimaryKey) -> bool:
        """Delete a record by primary key."""
        statement = delete(self.model).where(self._pk_column == obj_id)
        result = self._session.execute(statement)
        return cursor_rowcount(result) > 0

    def delete_many(self, ids: IdList) -> int:
        """Delete multiple records by primary key."""
        return delete_by_ids_model(self._session, self.model, list(ids))

    def delete_all(self) -> int:
        """Delete every row for this model. Dev/ops only — prefer ``delete_where`` in app code."""
        result = self._session.execute(delete(self.model))
        return cursor_rowcount(result)

    def batched_purge_ids(
        self,
        *,
        criteria: list[SqlFilter],
        batch_size: int,
    ) -> int:
        """Delete rows matching ``criteria`` in ``batch_size`` chunks, committing each batch."""
        require_batch_size(batch_size)
        pk_key = self._pk_column.key
        total = 0
        while True:
            rows = self.statement().select_columns(self._pk_column).where(*criteria).limit(batch_size).mappings().all()
            ids = extract_primary_keys(rows, pk_key)
            if not ids:
                break
            total += self.delete_many(ids)
            self._session.commit()
        return total

    def assemble_selection(
        self,
        selection: QuerySelection[T],
        *,
        statement: StatementQueryBuilder[T] | None = None,
    ) -> StatementQueryBuilder[T]:
        """Apply root scope and immutable selection once, before lookup/count/page."""
        if selection.model is not self.model:
            raise TypeError("Selection belongs to another repository model")
        selected = self.statement().select_entity() if statement is None else statement
        try:
            if selected.model is not self.model or selected.session is not self.session:
                raise TypeError("Selection builder belongs to another repository or session")
            selected = self.apply_scope(selected)
            if selected.model is not self.model or selected.session is not self.session:
                raise TypeError("Repository scope changed selection ownership")
        except NotImplementedError as error:
            raise TypeError("Selection builder must expose model and session ownership") from error
        for join in selection.joins:
            selected = selected.join(join.target, join.onclause, isouter=join.isouter)
        selected = selected.where(*selection.criteria)
        if selection.load_options:
            selected = selected.options(*selection.load_options)
        if selection.ordering:
            selected = selected.order_by(*selection.ordering)
        if selection.lock is not None:
            selected = selected.with_for_update(of=selection.lock.of, skip_locked=selection.lock.skip_locked)
        if selection.execution:
            selected = selected.execution_options(**selection.execution)
        return selected

    def apply_scope(self, statement: StatementQueryBuilder[T]) -> StatementQueryBuilder[T]:
        """Host override hook, invoked after projection initialization."""
        return statement

    def find_entity(self, *, criteria: Sequence[SqlFilter], lock: bool = False) -> T | None:
        require_lookup_inputs(criteria)
        query = self.apply_scope(self.statement()).where(*criteria)
        if lock:
            query = query.with_for_update()
        return query.scalars().first()

    def find_row(
        self,
        *,
        criteria: Sequence[SqlFilter],
        columns: Sequence[SQLColumnExpression[object]],
        lock: bool = False,
    ) -> RowMapping | None:
        require_lookup_inputs(criteria, columns)
        query = self.apply_scope(self.statement().select_columns(*columns)).where(*criteria)
        if lock:
            query = query.with_for_update()
        return query.mappings().first()

    def count_scoped(self, *, criteria: Sequence[SqlFilter]) -> int:
        require_lookup_inputs(criteria)
        return self.apply_scope(self.statement().select_entity()).where(*criteria).count()

    def statement(self) -> StatementQueryBuilder[T]:
        """Return a fluent statement builder for reads on this model (default read path)."""
        factory = self.maybe_factory
        if factory is not None:
            return factory.create_statement(self.model)
        return SqlAlchemyStatementBuilder(self._session, self.model)

    def for_repo[R: BaseRepository[Any, Any]](self, repo_class: type[R]) -> R:
        """Return a typed entity repository sharing this session and factory.

        Raises ``FactoryRequiredError`` when no factory was configured.
        """
        return self.factory.get_repository(repo_class)
