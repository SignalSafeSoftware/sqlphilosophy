# sqlphilosophy current-state summary

Updated 2026-11-08. This checkpoint verifies local source-manifest versions and documentation ownership. It does not establish registry publication, deployment or a new full-package audit.

## Documentation checkpoint — 2026-11-08

The simulator editor follow-up preserves this package's existing package ownership and source metadata. No implementation or dependency change for this package is introduced by the collection layout, row highlight or Delete-spacing work. See the [ecosystem checkpoint](../../docs/current-state-summary.md) for the current host/candidate boundaries. Tests for this package were not rerun in this documentation-only refresh; historical verification remains dated evidence.

## Current role and source metadata

Generic SQLAlchemy repository/query/session foundations, independent of product routing and UI.

| Distribution | Source version | Source authority |
| --- | --- | --- |
| `sqlphilosophy` | `0.3.6+composition.20261102` | [`pyproject.toml`](../pyproject.toml) |

Source versions, installed host versions and staged candidate versions are separate authorities. See the [complete ecosystem inventory](../../docs/package-inventory.md) and [DeliveryPlus consumption summary](../../../DeliveryPlus/docs/ai/signalsafe-packages.md).

## Current integration checkpoint

No implementation, API, dependency, adoption or release change for this package is claimed by the simulator-editor extraction. Only its source metadata and documentation entry points were refreshed here; tests for unrelated packages were not rerun. Current DeliveryPlus local Home/database boundaries are described by the [project context](../../../DeliveryPlus/docs/ai/project-context.md), not by older proposed-tenancy notes.

## Historical inspection record

The preserved material below describes its original dated inspection. Its uses of “current”, version tables, planned tenancy work and test counts are historical; the source snapshot above and current host documentation take precedence. No new verification of those older claims is implied.

Source inspection: 2026-10-15. This records the local source state and a future DeliveryPlus change; it does not certify registry publication, deployed versions or new test execution.

### Current source

Portable sync/async SQLAlchemy repositories, statement builders, sorting/pagination and strict row decoders.

| Language | Distribution | Source version | Authority |
| --- | --- | --- | --- |
| Python | `sqlphilosophy` | `0.3.3` | `src/sqlphilosophy/VERSION` |

`BaseRepository` and `AsyncBaseRepository` receive a mapped model, caller-owned Session/AsyncSession and optional factory. They do not resolve customers, choose databases or define a Company abstraction. Normal CRUD stages/flushes within the caller's transaction; application services retain commit/rollback ownership.

### Planned customer-subdomain impact

Keep the generic repository API. DeliveryPlus selects an approved customer database and constructs the session/factory before calling this library; a database-per-customer design does not justify hostname parsing, registry lookups, Company mixins or implicit tenant filters here. Host migrations and authorization criteria remain outside this package.

Status: **No shared tenancy change expected; host session/factory construction changes.** This documentation refresh changes no runtime code, API contract, dependency, artifact pin or package version.

The DeliveryPlus [feature plan](../../../DeliveryPlus/docs/features/customer-subdomains.md) owns the proposed direct `company123.deliveryplus.local` login and one database per customer. Company records, trusted host registry, central entitlement definitions and company grants remain administration-only; opaque auth/job tenant identity remains a host security boundary. Portable packages must not recreate Company as a renamed generic entity. The [ecosystem summary](../../../DeliveryPlus/docs/ai/signalsafe-packages.md) maps related packages and the host [architecture handoff](../../../DeliveryPlus/docs/ai/project-context.md) separates current implementation from the target.

### Evidence and next checks

- [`src/sqlphilosophy/sync/repository.py`](../src/sqlphilosophy/sync/repository.py) (line 43)
- [`src/sqlphilosophy/aio/repository.py`](../src/sqlphilosophy/aio/repository.py) (line 46)
- [`src/sqlphilosophy/sync/protocols.py`](../src/sqlphilosophy/sync/protocols.py) (line 21)

Retain the existing sync/async transaction and repository gates. Database isolation and selected-session tests belong in the host; this documentation refresh does not rerun the library test matrix.

- Connection pool lifecycle, customer migration orchestration and cross-database reporting must be verified in the host implementation.
