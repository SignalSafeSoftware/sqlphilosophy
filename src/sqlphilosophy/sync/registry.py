"""One explicit model-to-repository registry; factories own session-scoped caching."""

from collections.abc import Callable
from typing import cast, overload

from sqlalchemy.orm import DeclarativeBase, Session

from sqlphilosophy.sync.protocols import RepositoryFactory
from sqlphilosophy.sync.read_repository import ReadModel, ReadRepository
from sqlphilosophy.sync.repository import BaseRepository


class RepositoryRegistry[Factory: RepositoryFactory]:
    """Resolve exact mapped and read-model registrations without opening sessions."""

    def __init__(self) -> None:
        self._builders: dict[type[object], object] = {}

    @overload
    def register[Model: DeclarativeBase](
        self,
        model: type[Model],
        builder: Callable[[Session, Factory], BaseRepository[Model, Factory]],
    ) -> None: ...
    @overload
    def register[Model: ReadModel](
        self,
        model: type[Model],
        builder: Callable[[Session, Factory], ReadRepository[Model, Factory]],
    ) -> None: ...
    def register(self, model: type[object], builder: object) -> None:
        if not issubclass(model, (DeclarativeBase, ReadModel)):
            raise TypeError("Repositories require a mapped or nominal read model")
        if model in self._builders:
            raise ValueError("A model already has a repository registration")
        if not callable(builder):
            raise TypeError("Repository builders must be callable")
        self._builders[model] = builder

    @overload
    def repository[Model: DeclarativeBase](
        self, model: type[Model], session: Session, factory: Factory
    ) -> BaseRepository[Model, Factory]: ...
    @overload
    def repository[Model: ReadModel](
        self, model: type[Model], session: Session, factory: Factory
    ) -> ReadRepository[Model, Factory]: ...
    def repository(self, model: type[object], session: Session, factory: Factory) -> object:
        registered = self._builders.get(model)
        if registered is None:
            if issubclass(model, ReadModel):
                raise LookupError("Read models require an explicit repository registration")
            if not issubclass(model, DeclarativeBase):
                raise TypeError("Repositories require a mapped or nominal read model")
            return BaseRepository(model, session, factory)
        builder = cast(Callable[[Session, Factory], object], registered)
        repository = builder(session, factory)
        expected = ReadRepository if issubclass(model, ReadModel) else BaseRepository
        if not isinstance(repository, expected):
            raise TypeError("Repository builders must return their model's repository kind")
        if repository.model is not model or repository.session is not session or repository.factory is not factory:
            raise ValueError("Repository construction changed its model, session or factory")
        return repository
