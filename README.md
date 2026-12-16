# sqlphilosophy

[![Build](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/workflows/ci.yml/badge.svg?branch=main&event=push)](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/workflows/ci.yml)
[![Quality gate](https://sonarcloud.io/api/project_badges/measure?project=SignalSafeSoftware_sqlphilosophy&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=SignalSafeSoftware_sqlphilosophy)
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=SignalSafeSoftware_sqlphilosophy&metric=coverage)](https://sonarcloud.io/summary/new_code?id=SignalSafeSoftware_sqlphilosophy)
[![PyPI version](https://img.shields.io/pypi/v/sqlphilosophy?logo=pypi)](https://pypi.org/project/sqlphilosophy/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/main/LICENSE)

Current source and planned customer-subdomain impact: [current-state summary](docs/current-state-summary.md).

Portable SQLAlchemy repository kit: sync and async CRUD, fluent statement builders, sort/pagination, Core SQL helpers, and optional audit listeners.

| | |
|---|---|
| **PyPI** | [`sqlphilosophy`](https://pypi.org/project/sqlphilosophy/) |
| **GitHub** | [SignalSafeSoftware/sqlphilosophy](https://github.com/SignalSafeSoftware/sqlphilosophy) |
| **Import** | `sqlphilosophy` (`__version__` only) — use explicit submodules for APIs |
| **Python** | 3.12+ |
| **License** | MIT — see [LICENSE](./LICENSE) |

See [immutable query selections](docs/usage/immutable-selection.md) for model/session-bound composition, and [the current release changefile](docs/releases/2026-12-16-query-selection.md) for the additive `0.4.1` migration.

## Documentation

| Resource | Description |
|----------|-------------|
| [Repository guide](./docs/repository-guide.md) | Entry point: overview, transaction model, links to usage pages |
| [Usage examples](./docs/usage/) | Focused sync/async code examples by feature area |
| [Strongly typed repositories](./docs/usage/strongly-typed-repositories.md) | Typed subclasses, factories, protocols, and service patterns |
| [Service factory composition](./docs/usage/service-factory-composition.md) | Compose sqlPhilosophy SQL repos with servicePhilosophy business services |
| [Before/after SQLAlchemy](./docs/usage/before-after-sqlalchemy.md) | Migration examples: direct SQLAlchemy vs repository-centered code |
| [Feature matrix](./docs/feature-matrix.md) | Full sync/async capability map |
| [Typed repository (sync)](./docs/examples/typed_repository_sync.py) | Runnable factory + domain repo example |
| [Typed repository (async)](./docs/examples/typed_repository_async.py) | Async counterpart |

## What this package does

- **Repository pattern** for a single mapped model (`BaseRepository`, `AsyncBaseRepository`).
- **Fluent query builders** with pagination/sort (`StatementQueryBuilder`, `ListQuery`, `SortConfig`).
- **SQL helpers** for row mapping, partial updates, and developer-defined fragments via **`sqlphilosophy.trusted_sql`**.
- **Opt-in strict row decoders** via `sqlphilosophy.strict` for non-coercing
  scalars, timestamps, enums, collections, UUIDs, and recursive JSON.
- **Optional audit listeners** and timestamp mixins.

## What this package does not do

- Migrations, schema design, or connection pooling configuration.
- Authorization, multi-tenant isolation, or query sandboxing.
- Automatic commits for normal CRUD — see [Transaction ownership](#transaction-ownership).

## Install

```bash
pip install sqlphilosophy
```

Async ORM (`AsyncSession`) also needs greenlet:

```bash
pip install sqlphilosophy[async]
```

Requires Python 3.12+ and SQLAlchemy 2.x.

## Quick start (sync)

```python
from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from sqlphilosophy.sorting import ListQuery
from sqlphilosophy.sync.repository import BaseRepository


class Base(DeclarativeBase):
    pass


class Widget(Base):
    __tablename__ = "widget"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))


engine = create_engine("sqlite:///:memory:", future=True)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

with SessionLocal() as session:
    repo = BaseRepository(Widget, session)
    repo.create(name="alpha")  # stages + flush; does not commit
    session.commit()

    rows, total = repo.statement().fetch_page(ListQuery.from_page(page=1, size=20))
    assert total >= 1
```

**Async:** use `AsyncSession`, `AsyncBaseRepository` from `sqlphilosophy.aio.repository`, and `await` on repository/builder terminals. See the [repository guide](./docs/repository-guide.md).

## Package layout

| Module | Contents |
|--------|----------|
| `sqlphilosophy` | `__version__` only |
| `sqlphilosophy.types` | Portable typing aliases |
| `sqlphilosophy.sql` | Row mapping, partial updates, Core helpers (re-exports `trusted_sql`) |
| `sqlphilosophy.strict` | Opt-in non-coercing row decoders and strict JSON validation |
| `sqlphilosophy.trusted_sql` | Developer-trusted SQL fragments — see [SECURITY.md](./SECURITY.md) |
| `sqlphilosophy.sorting` | `ListQuery`, `SortConfig`, `SortSpec` |
| `sqlphilosophy.sync` / `sqlphilosophy.aio` | Repositories, query builders, factory protocols |
| `sqlphilosophy.audit` | Optional listeners and timestamp mixins |

## Transaction ownership

- **`create` / `add` / `update_partial` / `remove` / `delete_*` / `update_where`** — flush or execute DML; **caller commits**.
- **`delete_all()`** — bulk delete; **does not commit**.
- **`batched_purge_ids(..., batch_size=...)`** — deletes in batches and **commits after each batch**; requires **`batch_size >= 1`**. Authorize in application code first.

## Raw SQL trust boundaries

Identifiers and SQL fragments (table/column names, `ORDER BY` text, sort allowlists) must be **developer-defined**, never built from end-user input. User **values** use bind parameters.

Import trusted helpers from **`sqlphilosophy.trusted_sql`** (`sql_table`, `col_eq`, `col_icontains`, `col_range`, `literal_order_expr`, …). The same names are re-exported from `sqlphilosophy.sql`. Details: [SECURITY.md](./SECURITY.md) and the [repository guide](./docs/repository-guide.md).

## Development

This repo uses [uv](https://docs.astral.sh/uv/) and [Ruff](https://docs.astral.sh/ruff/):

```bash
uv sync --extra dev
uv run pytest
uv run ruff check src tests docs/examples scripts
uv run ruff format --check src tests docs/examples scripts

# Run the standalone examples too (SQLite in-memory; pytest also exercises their behavior)
uv run --extra dev python docs/examples/typed_repository_sync.py
uv run --extra dev python docs/examples/typed_repository_async.py

# Install the exact audited builder before a normal build or the smoke script.
uv pip install --python .venv/bin/python --require-hashes --only-binary :all: --no-deps -r build-constraints.txt
.venv/bin/python -m build --no-isolation
```

Normal builds and editable CI installations use the hash-pinned setuptools/wheel/
packaging closure in `build-constraints.txt`, installed before disabling build
isolation. The required audit also checks `build-minimum-constraints.txt`; the
smoke job rebuilds and verifies installed artifacts with that declared minimum
cohort. This keeps PEP517 tools out of runtime dependencies and prevents an
unrecorded isolated builder from bypassing the full-lock audit.

The pytest command requires 100% line and branch coverage across the runtime,
runnable examples and full-lock audit exporter. Base-builder error contracts are
measured; there is no blanket exclusion for `NotImplementedError`. The existing
installed-wheel smoke script remains a test harness and validates the normal wheel
and source distribution in a disposable environment.

The required Sonar job separately tests the shared verifier at 100% branch coverage,
checks every tracked executable source against `sonar-coverage.json`, and rejects
unresolved code findings (including Accepted), unreviewed hotspots, dependency
risks and nonzero overall/new uncovered counts. It checks the actual checkout
revision and analysis scope. Missing provider access is a verification failure;
a passing scanner badge alone does not qualify the package. See the
[shared CI instructions](.codex/skills/sonar-code-audit/references/ci-enforcement.md)
for the pinned local verifier commands. Fork runs cannot qualify without trusted
analysis, and tag scans must match the current Git default revision.

## Security

See [SECURITY.md](./SECURITY.md) for vulnerability reporting and SQL trust boundaries.

## Releasing

See [RELEASING.md](./RELEASING.md) for GitHub + PyPI trusted publishing. See [CHANGELOG.md](./CHANGELOG.md).

## License

MIT — see [LICENSE](./LICENSE).

## Expression lookups and scope overrides (0.3+)

Both repository bases provide `find_entity(criteria=..., lock=False)`, `find_row(criteria=..., columns=..., lock=False)` and `count_scoped(criteria=...)`. Criteria must not be empty; projected lookups also require columns. Entity lookups return a mapped object, projected lookups return RowMapping, and absence returns None. These methods never commit.

Override `apply_scope(statement)` for additional predicates on these helpers. It runs after projection initialization, because `select_columns`/`select_entity` reset the builder's SELECT. This hook does not implicitly scope existing CRUD helpers or arbitrary builder calls: keep ownership checks in named application repository methods. Existing `first`, `get_by_id`, `count` and statement APIs remain available and unchanged.

The verified 0.3.5 release includes these lookup APIs, strict decoders, explicit
composite identities, repository registration and UNION/subquery composition. Use a named application
repository method to own each model-specific projection, ordering and policy;
compose its query with `statement()` or these lookup helpers instead of
scattering `select()` calls through controllers/services. Core SQL helpers remain
available for explicit SQL boundaries; a repository does not supply authorization.

The supported dependency range remains SQLAlchemy 2.x. DeliveryPlus native's
2.0.49 constraint and RuleAtlas's separate 2.1.5 minimum are host decisions;
upgrading this package does not silently change either host lock. Coordinated
candidate verification exercises both SQLAlchemy versions before release.

### Explicit composite-key resources


`sqlphilosophy.sync.composite.CompositeRepository` is an opt-in repository for mapped composite primary keys. It validates complete ordered identities and preserves caller-owned transactions, scoped reads, locks and writable allowlists. Existing `BaseRepository` and asynchronous scalar APIs are unchanged. ApiPhilosophy resource adapters select this repository only through an explicit host `composite_repository(model)` resolver.


Repository-owned projections may compose same-session selections with
`first.union_all(second).as_subquery("combined")` and use the returned `.c` columns
in another repository statement. The UNION builder snapshots both scoped arms; it
does not add scopes or change either arm. Apply each repository's visibility scope
before composition. Column counts must agree and conflicting explicit bound
parameters are rejected. `as_subquery()` preserves bound values. Sync and async
builders support the same API; execute the outer projection through its builder.

## SQLAlchemy 2.1 migration

Version 0.4.0 requires SQLAlchemy `>=2.1.10,<2.2`. SQLAlchemy now types a single selected model as `Select[Model]` instead of `Select[tuple[Model]]`. Public composed statements use variadic row annotations; callers should use repository `scalars()`/`find_entity()` for model results and explicit row decoders for projections. Query execution, repository scopes, locks and caller-owned transactions are unchanged. Keep the 0.3.x release for SQLAlchemy 2.0 applications, using SQLAlchemy 2.0.59 or newer within 2.0 for the corresponding security fix. See the maintainer's [security advisory](https://github.com/sqlalchemy/sqlalchemy/security/advisories/GHSA-r8f3-r58r-x62g).
