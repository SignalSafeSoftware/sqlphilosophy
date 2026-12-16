# Immutable repository selections

```python
from sqlphilosophy.query_selection import QuerySelection

selection = QuerySelection(User).where(User.active.is_(True)).order_by(User.id)
page = repository.assemble_selection(selection).limit(20).offset(0).scalars().all()
```

The repository must own `User` and the execution session. Its normal visibility scope runs once before selected criteria/joins are assembled. Add locks, loader options and scalar execution flags through the selection's fluent methods. Each method returns a new immutable value; caller-owned collections and dictionaries cannot alter an existing selection. Schema-translation and compiled-cache overrides are deliberately excluded from request-local values; structured settings stay on repository-owned builders.

Use `SqlAlchemyStatementBuilder.for_metadata(User)` only for SQL metadata composition; terminal execution still requires a session. `ReadModel` and `ReadRepository` are defined in `sqlphilosophy.sync.read_repository`; audit timestamp models remain in `sqlphilosophy.audit.model`. The [runnable typed repository example](../examples/typed_repository_sync.py) uses selections through the same repository API.
