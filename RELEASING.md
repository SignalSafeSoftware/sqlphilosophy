## Coordinated 0.4.1 prerequisite — 2026-12-16

The user authorized package publication, dependency-order updates and relevant GitHub Pages deployment. This additive SQL release precedes API Philosophy/host adoption. Package CI SonarCloud is allowed; DeliveryPlus scans remain excluded. Keep existing coverage, dependency and trusted OIDC publisher gates intact. Publish immutable `v0.4.1` only after the exact reviewed default-branch revision passes, then verify registry wheel/source bytes before dependent locks are finalized. See [the changefile](docs/releases/2026-12-16-query-selection.md).

# Releasing `sqlphilosophy`

The current published release is **0.3.6**, verified from PyPI metadata. **0.4.0** is prepared for SQLAlchemy 2.1; publish only after its reviewed source, complete checks and exact artifacts are approved. Repository: [SignalSafeSoftware/sqlphilosophy](https://github.com/SignalSafeSoftware/sqlphilosophy).

## Checks and artifacts

```sh
uv sync --frozen --extra dev
uv lock --check
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy --strict src tests/typing --install-types --non-interactive
uv run bandit -r src -q
uv run pytest -q
uv pip install --python .venv/bin/python --require-hashes --only-binary :all: --no-deps -r build-constraints.txt
.venv/bin/python scripts/smoke_package.py
```

The smoke script builds wheel/sdist, validates metadata, installs the actual wheel
in a clean environment, and verifies public imports and `py.typed`. Inspect both
archives for source/metadata ownership before approving their hashes.
Run both SQLite examples (`docs/examples/typed_repository_sync.py` and
`docs/examples/typed_repository_async.py`) and verify SQLAlchemy 2.1.9 in disposable environments. SQLAlchemy 2.0 hosts must retain the existing 0.3.x package until explicitly migrated.

Build declarations use setuptools `>=84.2.1,<85` and wheel `>=0.46.2,<1`.
`build-constraints.txt` seals the observed current builder (setuptools 84.2.1,
wheel 0.48.0 and the owning lock's packaging 26.4), with official distribution
hashes. `build-minimum-constraints.txt` qualifies wheel 0.46.2 with the same
setuptools minimum and packaging closure. CI audits both graphs at all severities
and runs the normal build/metadata/installed-wheel smoke under each. Editable
installs use `--no-build-isolation`; smoke and publishing use
`python -m build --no-isolation` after hash-installing the applicable tool graph.
The publish job repeats the exact current-builder audit before building.
They are build tools, not runtime dependencies. The source version, built metadata,
imported version and approved tag must agree; do not select a tag from a dirty checkout.

## Coordinated unpublished dependencies

For release preparation, test exact built upstream archives in disposable consumers.
A candidate dependency need not already exist in the public registry. Do not invent
registry URLs/hashes, commit temporary local source overrides, or claim a stale lock
passed frozen verification. Publish approved upstream packages first; regenerate
this repository's real registry lock, rerun frozen CI and installed-artifact checks,
and verify the runtime payload matches the reviewed candidate before dependent publication.

## Existing workflow interfaces

`.github/workflows/ci.yml` runs checks/tests on PRs. Same-repository PRs scan only
with the `scan` label; forks receive no scanner secret. Pushes to `main`, `v*`
tags and manual dispatch run scanning. Release requires successful checks, tests,
scan and package smoke; a skipped/failed scan cannot publish.

**Manual dispatch on `main` is a publishing action.** It is not a check-only preview.
After explicit release approval and all required checks, use the exact approved
`v0.4.0` tag on the reviewed main commit (or the existing approved main dispatch).
A PR, release note or this file does not itself authorize tag creation or upload.
Do not retag or retry a version until registry readback proves whether it exists.

## Publisher identity and verification

Existing PyPI trusted publisher: owner `SignalSafeSoftware`, repository `sqlphilosophy`,
workflow `ci.yml`, environment `pypi`. GitHub grants `id-token: write` only to the
publish job. Scanner configuration uses `PACKAGES_SONAR_TOKEN`; no credential
values belong in docs, build artifacts or review packets. Automatic Sonar analysis
must remain off because CI submits coverage-backed analysis.

After publication, read back wheel/sdist and metadata from PyPI, check version,
license, dependencies, imports and runtime/source hashes, then update the coordinated
consumer locks. Registry success and host adoption/deployment are separate evidence.
