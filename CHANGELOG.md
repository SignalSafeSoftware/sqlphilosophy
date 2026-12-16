# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.2.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.1] - 2026-12-16

### Added

- Immutable `QuerySelection` values for criteria, joins, loader options, ordering, locks and scalar execution flags. Repository assembly verifies exact model/session ownership and applies the repository visibility scope once before execution.
- Public statement-builder ownership, loader options and execution options; preserve metadata-only composition and explicit execution rejection.
- Keep audit models in `sqlphilosophy.audit.model` and nominal read identity in `sqlphilosophy.sync.read_repository`; no compatibility facade or duplicate model identity.
- Add scoped execution, immutable input, ownership rejection and packed import regressions; update the typed runnable example and release documentation.

### Security

- Require SQLAlchemy 2.1.10 to include the maintainer's fix for GHSA-r8f3-r58r-x62g; update the generated lock without unrelated dependency changes.

### Changed

- Analyze owned verification/configuration code and enforce complete dependency audits and the trusted-ref Sonar quality gate before the required package check can pass.
- Verify wheel imports in the clean installed interpreter instead of the editable source environment.

## [0.4.0] - Prepared 2026-11-24

### Changed

- Require SQLAlchemy 2.1.9 or newer within 2.1; retain existing query, scope and transaction behavior.
- Migrate public statement rows to SQLAlchemy 2.1 variadic `Select` annotations. Entity loading and scalar-result helpers retain their mapped model type.
- Enforce strict package and consumer typing checks alongside the existing 100% branch coverage gate.

Publication is a separate authorized action; the existing 0.3.x release remains available for SQLAlchemy 2.0 consumers.

## [0.3.5] - 2026-11-15

### Added

- Opt-in synchronous composite-key repositories with explicit identity and writable-field validation.
- Exact model-to-repository registries for synchronous and asynchronous factories; callers retain session, cache and transaction ownership.
- Same-session UNION ALL and subquery projection composition, with column-count and bound-parameter conflict checks.
- Public repository protocols declare the existing session, scope and entity-lookup contracts.


## [0.3.4] - 2026-10-21

### Changed

- Document repository-first query/scope ownership and exact-list decoder protections; retain SQLAlchemy 2.x compatibility and caller-owned transactions. Require the coordinated servicephilosophy 0.1.2 baseline.
- Bound build tooling to vetted setuptools 84.2.1+ within major 84 and wheel 0.46+ below 1.
- Release preparation only; publication is a separate approved operation.

## [0.3.3] - 2026-10-15

### Added

- Expression-based `find_entity`, projected `find_row`, and `count_scoped` helpers on sync/async repositories, with empty-input validation and optional locking.
- Overridable `apply_scope` hook applied after projection initialization so policy predicates survive `select_columns` and `select_entity`.


### Changed

- Accept immutable `Mapping` bind parameters consistently in sync/async bulk mutations, matching the public repository protocols.
- Support SQLAlchemy 2.1: drop the removed `sqlalchemy.ext.mypy` plugin from the mypy configuration and type scalar counts for 2.1's stricter `Result` typing.

## [0.3.0] - 2026-09-08

### Added

- Opt-in non-coercing row decoders for strict scalar, timestamp, enum,
  collection, UUID, and recursively validated JSON boundaries.

## [0.2.1] - 2026-08-30

### Changed

- Updated CI actions and locked development tooling for the maintained release workflow.

## [0.2.0] - 2026-07-10

### Added

- Dependency on [`servicephilosophy`](https://github.com/SignalSafeSoftware/servicephilosophy) (`servicephilosophy>=0.1.0`).
- Protocol tests for `ServiceRepositoryProtocol` / `RepositoryFactoryProtocol` layering (`tests/test_protocols.py`).

### Changed

- `BaseRepository` and `AsyncBaseRepository` now inherit from `ServiceRepository[FactoryT]` (factory wiring lives in servicePhilosophy; SQL/model/session behavior remains in sqlPhilosophy).
- Repositories expose factory accessors from the shared base:
  - `.factory` — returns the configured factory, or raises `FactoryRequiredError` when missing
  - `.maybe_factory` — returns the factory or `None`
  - `.has_factory` — `True` when a factory was provided at construction
- `BaseRepositoryProtocol` and `AsyncBaseRepositoryProtocol` extend `ServiceRepositoryProtocol`; SQL factory protocols extend `RepositoryFactoryProtocol`.

### Breaking

- `for_repo()` without a configured factory now raises `FactoryRequiredError` from `servicephilosophy` instead of `RuntimeError`. Update exception handlers accordingly.

### Documentation

- [Integration guide](./docs/integration/servicephilosophy.md) — adoption notes for servicePhilosophy.
- [Service factory composition](./docs/usage/service-factory-composition.md) — `ServiceFactory` with `.repositories` and `.services`.
- [Release archives](./docs/release.md) — clean `git archive` and upload hygiene.
- Repository guide and typed-repository usage docs describe the `ServiceRepository` / `BaseRepository` layering and business-service patterns.
- [Setup](./docs/usage/setup.md) documents PyPI vs optional editable `servicephilosophy` for local development.

### Repository hygiene

- `.gitignore` expanded for virtualenvs, caches, coverage output, build artifacts, macOS metadata, and `*.egg-info`.

## [0.1.9] - 2026-07-09

### Added

- **`sqlphilosophy.trusted_sql`** — developer-trusted SQL fragment helpers (`sql_table`, `col_eq`, `col_icontains`, `col_range`, order helpers); re-exported from `sqlphilosophy.sql` for compatibility.
- **Documentation site under `docs/`** — [repository guide](./docs/repository-guide.md), [feature matrix](./docs/feature-matrix.md), and focused usage pages under [`docs/usage/`](./docs/usage/).
- **Strongly typed repository guide** — [`docs/usage/strongly-typed-repositories.md`](./docs/usage/strongly-typed-repositories.md) (protocols, factories, service patterns).
- **Before/after SQLAlchemy guide** — [`docs/usage/before-after-sqlalchemy.md`](./docs/usage/before-after-sqlalchemy.md) (sync/async migration examples for SELECT/INSERT/UPDATE/DELETE).
- Runnable typed repository demos moved to [`docs/examples/typed_repository_sync.py`](./docs/examples/typed_repository_sync.py) and [`docs/examples/typed_repository_async.py`](./docs/examples/typed_repository_async.py) (factory caching, `ListQuery`, `SortConfig`, cross-repo `for_repo`).
- CI **docs example validation** in the `smoke-package` job.

### Changed

- README rewritten as a concise entry point linking to the expanded docs.
- **Ruff** replaces Flake8 for lint/format (`pyproject.toml`, CI, RELEASING); removed `.flake8`.
- Shared partial-update planning in `_repository_shared.PartialUpdatePlan`; production `assert` replaced with explicit validation/errors.
- Expanded unit tests; removed coverage-chasing test modules; **100%** coverage retained.

### Documentation

- Usage pages for setup, reads, writes, deletes, query builder, sorting, mapping helpers, SQL helpers, trusted SQL, audit, and typing aliases.
- Feature matrix links each API group to practical usage examples.

## [0.1.8] - 2026-07-09

### Added

- `BaseRepositoryProtocol` and `AsyncBaseRepositoryProtocol` — full CRUD surface for typed repository subclasses.
- Runnable strongly typed repository examples: [`docs/examples/typed_repository_sync.py`](./docs/examples/typed_repository_sync.py) and [`docs/examples/typed_repository_async.py`](./docs/examples/typed_repository_async.py).
- README section on the strongly typed repository + factory pattern.

### Changed

- `AsyncBaseRepository` now accepts a second type parameter (`U`) for the factory type, matching sync `BaseRepository[T, U]`.
- Repository and protocol session/factory attributes are `_session` and `_factory` (replacing public `session` on implementations).
- `RepositoryFactory` / `AsyncRepositoryFactory` `get_repository()` and `for_repo()` typing tightened with `cast` for domain repo constructors.
- `.flake8` config (`max-line-length=120`) aligned with CI.

### Fixed

- `test_row_mapping_unwraps_duck_typed_entity` patches `sqlphilosophy.sql.sa_inspect` (the code path `row_mapping` actually uses).

### CI

- Bump GitHub Actions: `setup-uv` 8.3.0, `github-script` 9, Sonar scan action 8.2.0; bump dev dependency `greenlet` 3.5.3.

## [0.1.3] - 2026-06-28

### Changed

- CI: pass Sonar token for package scans; pin GitHub Actions to reviewed SHAs; bump official action majors (`checkout`, `setup-python`, `upload-artifact`, `download-artifact`, `setup-uv`).
- Package smoke script: tighten sdist contents audit (required metadata files; exclude tests from sdist).

### Fixed

- Replace `tar` subprocess with stdlib `tarfile` in `scripts/smoke_package.py` (Bandit B607/B603).

## [0.1.2] - 2026-06-26

### Changed

- Track `uv.lock` for reproducible CI; restore `--frozen` installs in CI.
- Exclude `scripts/*` from coverage metrics (pytest-cov and Sonar).

### Fixed

- CI `uv export --frozen` without a tracked lockfile.

## [0.1.0] - 2026-06-26

### Added

- Initial public release on PyPI as `sqlphilosophy`.
- Explicit sync API: `sqlphilosophy.sync.repository`, `sqlphilosophy.sync.query`, `sqlphilosophy.sync.protocols`.
- Explicit async API: `sqlphilosophy.aio.repository`, `sqlphilosophy.aio.query`, `sqlphilosophy.aio.protocols`.
- Shared modules: `sorting`, `sql`, `types`, `audit` (context, listener, model).
- No root-level reexports; compatibility shim modules removed.
- `SECURITY.md`, Dependabot, production-readiness documentation updates.
- Expanded unit test coverage.
- Package artifact smoke test (`scripts/smoke_package.py`).

### Changed

- README boundaries and SQL/destructive helper documentation (Batch 4).

### CI

- Checks and tests on every PR; Sonar **`scan`** is label-gated on PRs and runs on tag push and manual dispatch (Batch 1).
- Publish only from manual **`main`** dispatch or **`v*`** tags (not PR labels); publish requires **`checks`**, **`tests`**, and **`scan`**.

### Documentation

- [RELEASING.md](./RELEASING.md) aligned with current **CI** publish job (not a separate `publish.yml`).

[Unreleased]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.3.3...HEAD
[0.3.3]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.3.0...v0.3.3
[0.2.1]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.1.9...v0.2.0
[0.1.9]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.1.7...v0.1.8
[0.1.3]: https://github.com/SignalSafeSoftware/sqlphilosophy/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/SignalSafeSoftware/sqlphilosophy/releases/tag/v0.1.2
[0.1.0]: https://github.com/SignalSafeSoftware/sqlphilosophy/releases/tag/v0.1.0

## 0.3.2 — unpublished candidate

Expose readonly sync/async repository session identity so host composition can reject services attached to another transaction.
