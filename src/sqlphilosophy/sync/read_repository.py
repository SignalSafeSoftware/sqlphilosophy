"""Nominal read models with session/factory ownership and no invented ORM mapping."""

from abc import abstractmethod
from typing import Protocol, overload, runtime_checkable

from servicephilosophy import ServiceRepository
from sqlalchemy.orm import DeclarativeBase, Session

from sqlphilosophy.sync.protocols import BaseRepositoryProtocol, RepositoryFactory


class ReadModel:
    """Identity of a computed, read-only resource; never a persisted table."""


class ReadRepository[Model: ReadModel, Factory: RepositoryFactory](ServiceRepository[Factory]):
    """Own a computed read on the caller's existing transaction and factory.

    Query assembly stays in ordinary SQL Philosophy repositories/builders. This
    class does not invent a mapped row, open a transaction or supply write methods.
    """

    def __init__(self, model: type[Model], session: Session, factory: Factory) -> None:
        if not issubclass(model, ReadModel):
            raise TypeError("Computed repositories require a nominal ReadModel")
        super().__init__(factory)
        self.model = model
        self._session = session

    @property
    def session(self) -> Session:
        return self._session


@runtime_checkable
class ReadRepositoryFactory(RepositoryFactory, Protocol):
    """Optional computed-read capability; mapped-only factories keep their contract."""

    @abstractmethod
    def get_repository[Repository](self, repo_class: type[Repository]) -> Repository:
        """Resolve the exact repository class, including nominal read repositories."""
        raise NotImplementedError

    @overload
    def repository[Model: DeclarativeBase](
        self, model: type[Model]
    ) -> BaseRepositoryProtocol[Model, RepositoryFactory]: ...
    @overload
    def repository[Model: ReadModel](self, model: type[Model]) -> ReadRepository[Model, RepositoryFactory]: ...
