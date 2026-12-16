# SQL Philosophy current source — 2026-12-16

Prepared release: `0.4.1`. It adds immutable query selections and preserves the existing public audit and nominal read-model definitions. Registry availability is verified separately by the authorized publishing workflow and archive receipt.

`QuerySelection` describes values only; `BaseRepository.assemble_selection` validates model/session ownership and applies `apply_scope` exactly once before joins, filters, count or page execution. Hosts retain authorization, session/cache lifecycle, transactions and relation policies. Metadata-only builders compose without sessions and still reject execution.

Use direct defining imports: `sqlphilosophy.query_selection.QuerySelection`, `sqlphilosophy.sync.read_repository.ReadModel`, and timestamp classes from `sqlphilosophy.audit.model`. This additive release avoids a second marker identity or compatibility `models.py` facade. See [selection examples](usage/immutable-selection.md) and [the release changefile](releases/2026-12-16-query-selection.md).

## Historical verification records

# sqlPhilosophy current state — 2026-11-15

Current verified release: 0.3.5. [The tag pipeline](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/43797501217) passed and anonymous PyPI wheel/sdist readback matched the tagged runtime source at `730e85d86a34ba56e83c2db4b0cfc68f2aab92af`. Consumer adoption remains a separate check.

The compatible additions are explicit composite identities, exact repository registration and repository-owned UNION ALL/subquery composition. Hosts retain policy, authorization, session/cache lifecycle and transactions. No host API, database selection or transport enters this library. Registry builders preserve exact model/session/factory identity; query composition preserves each authored scope and rejects conflicting binds.

See [the repository guide](repository-guide.md), [examples](examples/) and [changelog](../CHANGELOG.md). SQLAlchemy support remains 2.x.

## Prior release record

# sqlPhilosophy source and release preparation

Source baseline: verified main `57b82f96ee887f0c42faeb5dfa8c970995981060`.
This checkout prepares 0.3.4; public 0.3.3 remains the published baseline until a
separately approved release. This document certifies no host deployment.

Sync/async repositories own SQL statement composition, projection, ordering,
counts and persistence helpers. Applications supply model-specific repository
methods, session/factory lifecycle, authorization and transaction boundaries.
`apply_scope` affects the expression lookup helpers; it does not retroactively
scope all CRUD/query operations. See [the repository guide](repository-guide.md)
and [typed examples](examples/).

Strict decoders retain exact input checks, stable failures and object identity.
They never coerce booleans to numbers or list subclasses/custom class attributes
into plain lists. Raw SQL identifiers/fragments remain developer-owned; external
values must be bound. Normal CRUD does not commit; `batched_purge_ids` is the
explicit committing exception described in the [delete guide](usage/deletes.md).

SQLAlchemy stays `>=2.0,<3`; the candidate dependency baseline is
`servicephilosophy>=0.1.2,<0.2`. Build/test dependency locks are separate from
runtime support. Candidate wheels are tested with exact upstream candidate
archives; after upstream approval/publication, regenerate the real registry lock
and rerun frozen CI before publishing this dependent package. No temporary local
source overrides or fabricated registry URLs belong in the release source.
