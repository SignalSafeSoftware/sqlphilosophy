"""Nominal read registrations preserve exact model/session/factory ownership."""

import pytest
from sqlalchemy.orm import Session

from sqlphilosophy.sync.read_repository import ReadModel, ReadRepository
from sqlphilosophy.sync.registry import RepositoryRegistry
from test_protocols import _FakeFactory


class Computed(ReadModel):
    pass


class Other(ReadModel):
    pass


def test_read_repository_owns_only_the_existing_session(sync_session: Session) -> None:
    factory = _FakeFactory(sync_session)
    repository = ReadRepository(Computed, sync_session, factory)
    assert repository.model is Computed
    assert repository.session is sync_session
    assert repository.factory is factory
    assert not hasattr(repository, "create")
    assert not hasattr(repository, "delete")


def test_read_models_require_explicit_builders(sync_session: Session) -> None:
    factory = _FakeFactory(sync_session)
    registry = RepositoryRegistry()
    with pytest.raises(LookupError, match="explicit"):
        registry.repository(Computed, sync_session, factory)
    registry.register(Computed, lambda session, owner: ReadRepository(Computed, session, owner))
    repository = registry.repository(Computed, sync_session, factory)
    assert repository.model is Computed
    assert repository.session is sync_session
    assert repository.factory is factory
    with pytest.raises(ValueError, match="already"):
        registry.register(Computed, lambda session, owner: ReadRepository(Computed, session, owner))


@pytest.mark.parametrize("mismatch", ["model", "session", "factory", "kind"])
def test_read_registration_rejects_changed_ownership(sync_session: Session, mismatch: str) -> None:
    factory = _FakeFactory(sync_session)
    registry = RepositoryRegistry()
    with Session() as other:

        def build(session, owner):
            if mismatch == "kind":
                return object()
            return ReadRepository(
                Other if mismatch == "model" else Computed,
                other if mismatch == "session" else session,
                _FakeFactory(session) if mismatch == "factory" else owner,
            )

        registry.register(Computed, build)
        with pytest.raises((TypeError, ValueError), match="Repository"):
            registry.repository(Computed, sync_session, factory)


def test_nonnominal_read_repository_is_rejected(sync_session: Session) -> None:
    with pytest.raises(TypeError, match="nominal ReadModel"):
        ReadRepository(object, sync_session, _FakeFactory(sync_session))


def test_registry_rejects_undeclared_model_kinds(sync_session: Session) -> None:
    registry = RepositoryRegistry()
    with pytest.raises(TypeError, match="mapped or nominal"):
        registry.register(object, lambda session, owner: object())
    with pytest.raises(TypeError, match="mapped or nominal"):
        registry.repository(object, sync_session, _FakeFactory(sync_session))


def test_read_factory_typing_preserves_the_exact_repository_class(tmp_path) -> None:
    import subprocess
    import sys

    source = """from sqlphilosophy.sync.read_repository import ReadModel, ReadRepository, ReadRepositoryFactory
class Model(ReadModel): pass
class Repo(ReadRepository[Model, ReadRepositoryFactory]): pass
def lookup(factory: ReadRepositoryFactory) -> Repo:
    return factory.get_repository(Repo)
"""
    positive = tmp_path / "positive.py"
    positive.write_text(source)
    command = [
        sys.executable,
        "-m",
        "mypy",
        "--strict",
        "--follow-imports=silent",
        "--no-incremental",
        "--cache-dir",
        str(tmp_path / "mypy-cache"),
    ]
    result = subprocess.run([*command, str(positive)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    negative = tmp_path / "negative.py"
    negative.write_text(
        source
        + """def invalid(factory: ReadRepositoryFactory) -> str:
    return factory.get_repository(Repo)
"""
    )
    result = subprocess.run([*command, str(negative)], capture_output=True, text=True, check=False)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "[return-value]" in result.stdout
    assert "type-var" not in result.stdout
