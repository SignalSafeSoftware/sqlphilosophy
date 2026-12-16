"""Immutable, model-owned SQL selection values without sessions or execution hooks."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm.interfaces import ORMOption
from sqlalchemy.sql import SQLColumnExpression
from sqlalchemy.sql.selectable import FromClause

from sqlphilosophy.types import SqlFilter

type JoinTarget = type[DeclarativeBase] | FromClause

_FORBIDDEN_EXECUTION_OPTIONS = frozenset({"schema_translate_map", "compiled_cache"})


@dataclass(frozen=True)
class QueryJoin:
    target: JoinTarget
    onclause: SqlFilter | None = None
    isouter: bool = False


@dataclass(frozen=True)
class QueryLock:
    of: JoinTarget | None = None
    skip_locked: bool = False


@dataclass(frozen=True)
class QuerySelection[EntityT: DeclarativeBase]:
    """Describe a repository selection; fluent additions never mutate another caller."""

    model: type[EntityT]
    criteria: tuple[SqlFilter, ...] = ()
    joins: tuple[QueryJoin, ...] = ()
    load_options: tuple[ORMOption, ...] = ()
    ordering: tuple[SQLColumnExpression[object], ...] = ()
    lock: QueryLock | None = None
    execution: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        # Normalize direct construction as well as fluent calls. In particular,
        # caller-owned lists and execution dictionaries cannot alter a bound plan.
        object.__setattr__(self, "criteria", tuple(self.criteria))
        object.__setattr__(self, "joins", tuple(self.joins))
        object.__setattr__(self, "load_options", tuple(self.load_options))
        object.__setattr__(self, "ordering", tuple(self.ordering))
        if self.execution is not None:
            execution = dict(self.execution)
            if any(
                type(name) is not str
                or name in _FORBIDDEN_EXECUTION_OPTIONS
                or type(value) not in (bool, int, str, type(None))
                for name, value in execution.items()
            ):
                raise TypeError(
                    "Selection execution options require immutable scalar values without schema/cache overrides"
                )
            object.__setattr__(self, "execution", MappingProxyType(execution))

    def where(self, *criteria: SqlFilter) -> QuerySelection[EntityT]:
        return self._copy(criteria=criteria)

    def join(
        self,
        target: JoinTarget,
        onclause: SqlFilter | None = None,
        *,
        isouter: bool = False,
    ) -> QuerySelection[EntityT]:
        return self._copy(joins=(QueryJoin(target, onclause, isouter),))

    def outerjoin(self, target: JoinTarget, onclause: SqlFilter | None = None) -> QuerySelection[EntityT]:
        return self.join(target, onclause, isouter=True)

    def options(self, *options: ORMOption) -> QuerySelection[EntityT]:
        return self._copy(load_options=options)

    def order_by(self, *clauses: SQLColumnExpression[object]) -> QuerySelection[EntityT]:
        return self._copy(ordering=clauses)

    def with_for_update(self, *, of: JoinTarget | None = None, skip_locked: bool = False) -> QuerySelection[EntityT]:
        return self._copy(lock=QueryLock(of=of, skip_locked=skip_locked))

    def execution_options(self, **options: object) -> QuerySelection[EntityT]:
        """Bind scalar statement flags, never schema mappings or shared caches.

        Structured options remain available on repository-owned builders. They
        cannot be represented as immutable request-local selection values.
        """
        return self._copy(execution={**(self.execution or {}), **options})

    def _copy(
        self,
        *,
        criteria: tuple[SqlFilter, ...] = (),
        joins: tuple[QueryJoin, ...] = (),
        load_options: tuple[ORMOption, ...] = (),
        ordering: tuple[SQLColumnExpression[object], ...] = (),
        lock: QueryLock | None = None,
        execution: Mapping[str, object] | None = None,
    ) -> QuerySelection[EntityT]:
        return QuerySelection(
            model=self.model,
            criteria=(*self.criteria, *criteria),
            joins=(*self.joins, *joins),
            load_options=(*self.load_options, *load_options),
            ordering=(*self.ordering, *ordering),
            lock=self.lock if lock is None else lock,
            execution=self.execution if execution is None else execution,
        )
