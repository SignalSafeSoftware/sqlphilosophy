# OIDC publication and trusted-publisher inventory

Read this reference for package publication workflows, trusted-publisher reviews,
or changes to the publishing policy and its CI gates. It supplements, rather
than replaces, the existing zero-findings, dependency and native-coverage policy.

## Scope and evidence

Reconcile the current GitHub organization/repository inventory first. Record each
actual default branch and archived state. Exclude archived repositories and every
RuleAtlas repository from discovery targets, edits, registry administration and
CI package inventories. A removed delegation from an active package to an obsolete
repository is an inventory finding; removing it needs the applicable authority.
Never unarchive a repository to make this policy pass.

Keep three evidence classes separate:

1. **Source policy:** executable verification of checked-in workflows, their
   publisher/caller jobs, permissions, tooling and registry identity contracts.
2. **Observed registry inventory:** all current publisher configurations observed
   through the authenticated registry administration surface, with timestamp,
   observer and complete sanitized evidence. This is a reviewed snapshot.
3. **Publication evidence:** a particular uploaded artifact and its provenance.
   It does not establish that unused or obsolete publisher grants are absent.

Ordinary CI validates source policy and the recorded inventory's configuration.
Actual npm/PyPI publishing also requires a complete inventory observed no more
than **seven days** earlier. Missing, incomplete, future-dated or expired evidence
fails; there is no token-based fallback or emergency skip. An expired snapshot
does not prevent normal source checks, but it blocks publication. A scheduled
credential-free audit also reports expiry. A registry change requires a new full
observation; changing only the timestamp is not a refresh.

### Supported registry access and its limits

[npm's trust API](https://api-docs.npmjs.com/) and
[`npm trust list`](https://docs.npmjs.com/cli/commands/npm-trust/) can enumerate
all trust configurations, but documented access requires package write authority
and interactive two-factor authentication/OTP. It is not a least-privilege
unattended inventory interface. PyPI's supported administration interface is
the project's [Publishing page](https://docs.pypi.org/trusted-publishers/adding-a-publisher/);
its [API catalog](https://docs.pypi.org/api/) has no complete publisher-management
listing interface. PyPI's OIDC token endpoints and per-file integrity API are
not inventory endpoints.

CI therefore validates reviewed snapshots; it does **not** claim to enumerate
live registry settings on every run. There is a finite detection delay between
observations. Never scrape a browser session into CI, extract cookies/tokens,
store a maintainer password or OTP, or mint a publication token to simulate an
inventory read. Use an authorized maintainer's existing signed-in UI or npm's
supported interactive trust listing. A later supported read-only API can be
added without weakening completeness, identity or freshness requirements.

## Source and identity contracts

Each eligible repository owns `.github/publishing-policy.json`. Its reviewed
`publishers` array describes the exact registry/package, owner, repository,
workflow filename, environment and actions authorized for publication. Its
`workflowPolicy` identifies actual publishing jobs, reusable callers and normal
required-check producers. An exact `nonPublishingOidcJobs` inventory preserves
existing Pages/Sonar OIDC jobs separately; new or obsolete exceptions fail. Treat
changes to the expected identities as authority
changes requiring review, rather than regenerating expectations from whatever
the workflow happens to contain.

Run the source-policy CLI from the repository root with `--root .` and
`--policy .github/publishing-policy.json`. The CLI rejects alternate roots and
policy paths before filesystem access and reads from its current working
directory using the fixed policy path. This prevents caller-supplied CLI paths
from selecting an external checkout. Repository-contained document reads also
retain their descriptor-based symlink and traversal protections.

Use `.codex/skills/sonar-code-audit/scripts/verify_publishing.py` in the ordinary
required producer and in the unprivileged publishing source gate. Parse YAML
structure with the declared hash-pinned parser, preserving GitHub's `on` key and
rejecting duplicate keys. Install policy dependencies as hash-pinned binary
distributions with `--only-binary :all:`; there is no source-build fallback in
these reader jobs. Inspect every workflow for publication entrypoints;
do not search only for the literal string `npm publish`. Trace reusable callers,
JavaScript process invocations and repository-owned publish helpers. Unknown or
opaque publication mechanisms require explicit support and tests before use.

- npm/PyPI publishers use short-lived GitHub OIDC and job-scoped
  `id-token: write`, with only the other permissions their workflow needs.
  Reader/check jobs receive no registry credentials or OIDC write authority.
  A reusable caller may need an OIDC permission envelope even when its publish
  input is false; its actual child reader jobs must remain explicitly read-only.
- npm uses a supported GitHub-hosted runner, Node and npm version for trusted
  publishing. Preserve pinned supported tooling and the normal artifact flow.
  No `NPM_TOKEN`, `NODE_AUTH_TOKEN`, npm auth-file secret, password or token
  preflight may become a publishing fallback. Use the **calling workflow** as
  npm's identity when a reusable workflow contains the publish command.
- PyPI's publisher executes directly in the configured top-level workflow with
  the exact `pypi` environment and pinned maintained PyPA publishing action.
  Do not add a `password`, alternate repository URL or token credential. Preserve
  existing artifact-only publisher isolation, immutable artifact selection and
  digest validation; checks run in the read-only producer.
- Every actual publisher and publishing reusable caller depends directly on the
  source gate and fresh-inventory gate, and explicitly requires both to succeed.
  `always()`, `!cancelled()`, skipped jobs and partial dependency lists must not
  allow publication after a failed or skipped gate. Source checks in ordinary
  required producers must run as non-optional steps, so an unrequired standalone
  job is not the only enforcement.
- Keep all existing quality, consumer/runtime matrices, artifact guards, tag and
  default-branch protections. Do not dispatch a release to test this policy.
  Data Graph is a private GHCR application, not an npm/PyPI publisher; its GitHub
  token-based GHCR authentication is a distinct supported mechanism. Do not
  invent an npm/PyPI trusted publisher for it.

## Complete observation and refresh

Each publishing repository owns `.github/trusted-publishers.json`, separate from
its expected policy. Observe **every** publisher row for each package through
the authenticated management UI; include extra, obsolete and unknown-provider
rows rather than filtering them out. Inspect the complete table/section and any
pagination. Copy sanitized visible configuration text and the exact management
URL into evidence. Stable publisher IDs should be retained where exposed. Never
include passwords, hidden form values, CSRF tokens, cookies or personal account
data. An expected good row alongside an unwanted row is a failure.

The snapshot contains schema version, exact repository, UTC RFC3339 observation
time, source `authenticated-registry-management-ui`, observer, `complete: true`
and all observed publisher records. Publisher records contain `registry`,
`package`, `owner`, `repository`, `workflow`, `environment`, `permissions`,
`evidence` and optionally `id`. `evidence` contains the management URL and complete
sanitized visible publisher section/table. The expected policy uses the same
identity/action fields, without observed evidence or IDs.

For npm the API-native actions `createPackage` and `createStagedPackage` correspond
to the UI's `npm publish` and `npm stage publish`. For PyPI `upload` is a local
capability label for trusted publication, not a claimed per-binding UI permission
list. The existing nineteen npm bindings deliberately have an explicit `null`
environment in policy: they restrict owner/repository/caller workflow, but are
**not environment-restricted**. Do not describe them as such or silently create
an environment. All seven PyPI bindings require exactly `pypi`; empty, omitted,
`null`, `(Any)`, wildcard and mismatching environments fail. Owner, repository
and workflow never accept wildcards. Additional bindings, including former
`tree-spec-python` identities, fail even when a valid binding remains.

Refresh procedure:

1. Reconcile eligible repositories and actual publishing workflows. Read the
   existing expected contracts before inspecting live settings.
2. Observe complete registry inventories while signed in with existing authorized
   access. If access is unavailable, record the gap; never synthesize observations
   from the expected manifest or from last-upload provenance.
3. Compare every observed row with the reviewed expected contract. Fix an owning
   workflow mismatch or obtain authority for a necessary registry change. A safe
   reduction in access is still an actual setting change; use the applicable
   provider confirmation rules. Do not delete a legitimate publisher to match a
   mistaken contract.
4. Commit the complete sanitized evidence, real observation time and observer.
   Review the changes. Run both source and full inventory validators. Retain
   historical observations in Git history; do not overwrite historical external
   evidence records or fabricate a new observation time.

From the repository root, with the shared hash-pinned requirements installed:

```sh
python .codex/skills/sonar-code-audit/scripts/verify_publishing.py --root . --policy .github/publishing-policy.json --repository SignalSafeSoftware/REPOSITORY
python .codex/skills/sonar-code-audit/scripts/verify_publishers.py --policy .github/publishing-policy.json --inventory .github/trusted-publishers.json --repository SignalSafeSoftware/REPOSITORY
```

The inventory command's `--configuration-only` mode is for ordinary source CI.
Its output explicitly states that freshness was not checked. Never use it in
the publication gate or to claim a current registry audit. Full validation uses
the runner's current UTC time and the fixed seven-day limit.

## Verification and reporting

Mirror the executable verifiers, tests, pinned requirements and this reference
with the canonical sync tool and reviewed previous-resource hashes. Include new
authored checker code in meaningful native line/branch100 coverage and Sonar
production ownership; classify only its test harness as tests. Preserve all
existing risk checks and eligible-file inventories.

Test normal and malicious/boundary cases: duplicate YAML keys, token fallback,
missing OIDC permission, wrong caller workflow/environment, extra publisher,
obsolete repository, wildcard variants, incomplete inventory, missing evidence,
future dates, the exact seven-day boundary and expired evidence. Independently
review the integrated source/CI and forward-test the skill with realistic raw
observations. Run actionlint, appropriate package checks and the actual required
CI; verify default-branch results after any authorized merge.

Report source-policy status separately from observed registry configuration,
observation time/expiry and actual publication status. State unavailable access
and remaining broader scopes explicitly. Source enforcement does not disable a
registry's other account-level authentication mechanisms, and this maintenance
work does not itself authorize a package release or credential revocation.
