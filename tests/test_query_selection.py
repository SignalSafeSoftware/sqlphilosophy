"""Immutable query values preserve repository/session scope through execution."""

from dataclasses import FrozenInstanceError
from types import MappingProxyType

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session, defer

from conftest import Tag, Widget, WidgetTag
from sqlphilosophy.query_selection import QueryLock, QuerySelection
from sqlphilosophy.sync.query import SqlAlchemyStatementBuilder, StatementQueryBuilder
from sqlphilosophy.sync.repository import BaseRepository


def test_selection_copies_inputs_and_fluent_additions() -> None:
    criteria = [Widget.active.is_(True)]
    execution = {"populate_existing": True}
    original = QuerySelection(Widget, criteria=criteria, execution=execution)
    criteria.clear()
    execution.clear()
    extended = (
        original.where(Widget.id > 0)
        .outerjoin(WidgetTag, WidgetTag.widget_id == Widget.id)
        .join(Tag, Tag.id == WidgetTag.tag_id)
        .options(defer(Widget.name))
        .order_by(Widget.id)
        .with_for_update(of=Widget, skip_locked=True)
        .execution_options(yield_per=10)
    )
    assert len(original.criteria) == 1
    assert len(extended.criteria) == 2
    assert original.joins == ()
    assert len(extended.joins) == 2
    assert extended.joins[0].isouter
    assert not extended.joins[1].isouter
    assert extended.lock == QueryLock(Widget, True)
    assert isinstance(extended.execution, MappingProxyType)
    assert dict(extended.execution) == {"populate_existing": True, "yield_per": 10}
    assert dict(original.execution) == {"populate_existing": True}
    assert original.lock is None
    with pytest.raises(FrozenInstanceError):
        original.model = Tag
    with pytest.raises(TypeError):
        original.execution["populate_existing"] = False
    assert QuerySelection(Widget).execution_options(stream_results=True).execution == {"stream_results": True}
    assert QuerySelection(Widget, execution={}).execution == {}


@pytest.mark.parametrize(
    "options",
    [{1: True}, {"schema_translate_map": None}, {"compiled_cache": None}, {"custom": []}, {"custom": 1.5}],
)
def test_selection_rejects_mutable_or_context_replacing_execution(options) -> None:
    with pytest.raises(TypeError, match="immutable scalar"):
        QuerySelection(Widget, execution=options)


class ScopedRepository(BaseRepository):
    calls = 0

    def apply_scope(self, statement):
        self.calls += 1
        return statement.where(Widget.active.is_(True))


def test_assembly_scopes_joins_filters_count_page_and_statement_flags(sync_session: Session) -> None:
    sync_session.add_all(
        [
            Widget(id=1, name="one", active=True),
            Widget(id=2, name="hidden", active=False),
            Widget(id=3, name="other", active=True),
            Tag(id=1, label="selected"),
            WidgetTag(widget_id=1, tag_id=1),
            WidgetTag(widget_id=2, tag_id=1),
        ]
    )
    sync_session.flush()
    repository = ScopedRepository(Widget, sync_session)
    selection = (
        QuerySelection(Widget)
        .outerjoin(WidgetTag, WidgetTag.widget_id == Widget.id)
        .join(Tag, Tag.id == WidgetTag.tag_id)
        .where(Tag.label == "selected")
        .options(defer(Widget.name))
        .order_by(Widget.id.desc())
        .with_for_update(of=Widget, skip_locked=True)
        .execution_options(populate_existing=True)
    )
    builder = repository.assemble_selection(selection)
    assert repository.calls == 1
    assert builder.model is Widget
    assert builder.session is sync_session
    assert builder.count() == 1
    assert [row.id for row in builder.limit(1).offset(0).scalars().all()] == [1]
    sql = str(builder.build_select().compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE OF widget SKIP LOCKED" in sql
    assert builder.build_select().get_execution_options()["populate_existing"] is True
    assert builder.build_select()._with_options
    plain = repository.assemble_selection(QuerySelection(Widget), statement=repository.statement().select_entity())
    assert repository.calls == 2
    assert plain.count() == 2


def test_selection_must_match_repository_model(sync_session: Session) -> None:
    repository = BaseRepository(Widget, sync_session)
    selection = QuerySelection(Tag)
    with pytest.raises(TypeError, match="another repository model"):
        repository.assemble_selection(selection)


@pytest.mark.parametrize("mismatch", ["model", "session", "scope_model", "scope_session"])
def test_selection_assembly_rejects_changed_builder_ownership(sync_session: Session, mismatch: str) -> None:
    with Session() as other:

        class ChangedScope(BaseRepository):
            def apply_scope(self, statement):
                if mismatch == "scope_model":
                    return SqlAlchemyStatementBuilder(sync_session, Tag)
                if mismatch == "scope_session":
                    return SqlAlchemyStatementBuilder(other, Widget)
                return statement

        repository = ChangedScope(Widget, sync_session)
        builder = SqlAlchemyStatementBuilder(
            other if mismatch == "session" else sync_session,
            Tag if mismatch == "model" else Widget,
        )
        with pytest.raises(TypeError, match="ownership" if mismatch.startswith("scope") else "repository or session"):
            repository.assemble_selection(QuerySelection(Widget), statement=builder)


def test_builder_missing_ownership_is_rejected(sync_session: Session) -> None:
    class Unowned(SqlAlchemyStatementBuilder):
        @property
        def model(self):
            raise NotImplementedError

    repository = BaseRepository(Widget, sync_session)
    selection = QuerySelection(Widget)
    statement = Unowned(sync_session, Widget)
    with pytest.raises(TypeError, match="expose model and session"):
        repository.assemble_selection(selection, statement=statement)


@pytest.mark.parametrize("member", ["model", "session", "options", "execution_options"])
def test_optional_builder_extensions_fail_explicitly_when_unimplemented(sync_session: Session, member: str) -> None:
    builder = SqlAlchemyStatementBuilder(sync_session, Widget)
    fallback = getattr(StatementQueryBuilder, member)
    if isinstance(fallback, property):
        with pytest.raises(NotImplementedError):
            fallback.fget(builder)
    else:
        with pytest.raises(NotImplementedError):
            fallback(builder)
