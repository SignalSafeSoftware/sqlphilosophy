---
name: sonar-code-audit
description: Audit and remediate SonarCloud, SonarQube and SonarLint findings, dependency risks and coverage gaps; enforce complete inventories and 100% eligible owned-code coverage before package completion or merge. Enforce OIDC publication and complete, fresh trusted-publisher inventories. Use for Sonar reviews and package verification required by repository instructions.
metadata: { short-description: Enforce complete Sonar verification }
---

# Shared Sonar code and dependency audit

This is the shared package-completion policy. The personal skill at `~/.codex/skills/sonar-code-audit` is the canonical source; repository copies are synchronized portable mirrors. Use the canonical policy when available. Keep mirrors synchronized with the canonical installation’s `~/.codex/skills/sonar-code-audit/scripts/sync_package_policy.py`; preserve stricter package-specific rules in that package's instructions. Before updating executable mirror resources, use `--check` and supply a reviewed `--expected-previous-resources` SHA256 mapping; custom resource drift must stop synchronization before any repository is written.

A passing quality gate establishes only its configured conditions. It does not establish zero code issues, reviewed hotspots, complete language coverage or absence of dependency risks. Sonar's code-issue and dependency-risk inventories are separate evidence sources.

## Scope and authorization

- Read applicable `AGENTS.md`, package checks, Sonar configuration, dependency manifests/locks, coverage setup and publication workflows. Preserve existing work; use isolated checkouts when necessary.
- A requested audit is read-only by default. A requested fix authorizes scoped remediation and its necessary verification, including configured CI analysis already covered by that task. Do not repeatedly ask for existing authorization. An audit alone does not authorize uploads, upgrades, risk dismissal, gate changes, publication or deployment.
- Repository-required completion checks apply to package code, configuration and dependency work. Instruction-only changes need policy/link/syntax verification and the repository's required CI; do not invent application tests for wording. Inspect current risk evidence even when a dependency was not edited.
- Keep provider permissions, actual reviewer eligibility and user authorization distinct. Do not invent an external-reviewer requirement. Use the platform's legitimate review process when authorized; do not bypass a real approval requirement.
- Never expose tokens, browser credentials, secrets or sensitive logs. Use credentials only for their configured destination. Prefer connectors/APIs; use the existing signed-in UI when a private project cannot be queried otherwise. Do not extract browser tokens or cookies.

## Reconcile repository and provider scope

Build an explicit repository-to-Sonar-project manifest before a multi-package pass. Compare the actual repository inventory with all accessible organization projects, including renamed keys, nested/companion packages and provider-only projects. Resolve unmatched projects rather than assuming a local directory list is exhaustive. Record the actual Git default branch and the provider main branch separately; they must agree for completion. Carry explicit user exclusions through discovery, edits, CI and final reporting. Never mutate an excluded repository/project or silently import a deferred project.

## OIDC publication and publisher inventory

For eligible ecosystem packages, require OIDC-only npm/PyPI publishing and exact
reviewed package/repository/caller-workflow identities. Keep archived and RuleAtlas
repositories excluded. Run the shared source-policy verifier in required CI and
on every publishing path; no token/password fallback or skipped-gate bypass.

Read [publishing enforcement](references/publishing-enforcement.md) for source
contracts, supported registry access, complete observation and CI integration.
Ordinary CI checks recorded configuration; publication also requires a complete
maintainer-reviewed inventory observed within **seven days**. Reject extra,
obsolete or wildcard grants and fail on incomplete/unknown evidence. A reviewed
snapshot is not a live registry query, and publication provenance cannot establish
that unused grants are absent. Preserve the explicitly recorded npm no-environment
bindings without describing them as environment-restricted; PyPI requires `pypi`.

## Coverage completion standard

For in-scope package remediation and package completion, require **100% overall and new-code line and condition coverage for all eligible owned authored executable code**, plus the owning runner's applicable statement/function/branch thresholds. This includes runtime modules, scripts, generators, executable configuration, examples and nested packages in every owned language. A runtime-only 100% report or rounded Sonar 100% badge is insufficient: inspect raw uncovered line/condition counts and the eligible-file inventory.

Use meaningful normal, boundary and failure tests at the behavior's owning layer. Repair missing or incorrectly mapped coverage imports and uninstrumented files. Do not add duplicate assertions, synthetic execution without behavior checks, coverage ignores, source/test reclassification or exclusions to reach the target. Preserve tests and existing stronger checks. Generated/declaration-only files and genuinely unsupported non-executable languages may have documented non-eligibility; lack of a report for executable code is a failure, not an exception. Zero eligible new lines means not applicable, not invented 100%; require evidence of that denominator.

If a PR omits all five new coverage measures, complete overall raw coverage plus a validated nonempty native inventory can prove its new code covered; record that separate evidence while leaving its raw new denominators and percentage unknown. Branch omissions and incomplete evidence still fail.

Enforce the standard in the actual local test/coverage commands and required CI after the configured Sonar scan. CI must inspect uncovered counts, active issue inventories including Accepted, hotspot review and overall/new dependency-risk counts at all severities, fail on unknown or incomplete evidence, and verify analyzed identity/scope. A small-change coverage grace, new-code-only gate, high-only advisory filter or instructions without executable CI enforcement cannot satisfy this policy. Preserve independent advisory checks and supported runtime/peer/consumer matrices.

For executable integration details, read [CI enforcement](references/ci-enforcement.md). Use and test the shared verifier; include its own authored implementation in native coverage and Sonar ownership rather than introducing an omitted-language exception.

## Establish trustworthy analysis

Record repository, project key, branch/PR, commit, analysis identifier/time and new-code definition. Inspect both the PR and default branch. Final evidence must match the revision being completed; identify any documented unchanged-input equivalence instead of presenting stale analysis as current.

Distinguish editor diagnostics, server code issues, security hotspots and software composition analysis (SCA). Preserve their original severities and statuses. Do not claim a live panel was inspected without access.

A private project may return 401/403/404 or an empty search result to an unauthenticated client. Missing project metadata, missing permissions, failed endpoints or missing SCA reports are **unknown**, not a verified zero. Continue useful work through available authorized evidence and report the exact access gap.

Check source/test classification, generated exclusions, coverage imports and every owned language, nested package and manifest. A passing TypeScript analysis does not cover an omitted Python companion. Do not exclude handwritten source or tests to erase findings. Record valid generated-code exclusions and any genuine unsupported analysis.

Before executing a workflow, inspect its real triggers and side effects. In particular, a manual dispatch may publish; use a supported check-only path unless publication is authorized.

## Inventory code and dependency findings separately

Read all pages and relevant statuses, not only the gate badge or a filtered first page.

For code findings, record rule, category, severity/status, file/line, message, impact, analysis revision and new-versus-existing classification. Include bugs, vulnerabilities, maintainability findings and security hotspots. Compare with the declared new-code baseline; report existing debt without misclassifying it as introduced by this change.

For dependency risks, inspect the dedicated SCA/dependency view or report and the package's applicable advisory tools. Include current open/confirmed findings and newly disclosed risks affecting unchanged dependencies, not only dependencies added by this PR. Capture:

- package manager, dependency/version and affected manifest/lock;
- direct/transitive path and production/development scope;
- advisory/CVE/GHSA or license-policy identifier and risk type;
- Sonar risk severity separately from CVSS and other scanner ratings;
- status, first detection/new-code context, reachability evidence and supported fixed versions;
- known existing accepted/safe decisions, their rationale and applicability to this exact version and use.

Cover vulnerability, malicious-package and prohibited-license findings where the configured service supports them. Use the existing license policy; do not invent legal clearance or silently disable license checks. Development-only use does not by itself justify dismissal. Verify classification against the actual installed/resolved graph when scanner scope is ambiguous.

Cross-check applicable GitHub dependency alerts/review, npm/Python advisory scans and container reports. Record severity thresholds, scope filters and disabled checks. A high-only gate, PR-diff review or successful install does not inventory all current dependency risks. Tool disagreement requires investigation rather than choosing whichever result passes.

Audit the declared minimum and supported peer/runtime cohorts as well as the owning lockfile. A safe locked version does not repair a manifest range or advertised compatibility lane that still permits a vulnerable version. Migrate affected declarations, callers and real consumer matrices together; audit each resolved cohort and preserve normal artifact provenance.

## Remediate the owning cause

Trace a finding before changing code. Preserve contracts, authorization, transaction boundaries, typing, runtime/tooling separation and package ownership. Follow the repository's compatibility, regression, release and deprecated-code guidance.

For a dependency fix, verify authoritative advisory/release information and choose a maintained compatible version or a justified migration. Update the owning manifest and generated lock together; do not fabricate registry availability, hashes or unsupported resolutions. Verify actual installed versions and transitive chains. Coordinate prerequisite packages when required, without publishing unrelated work or creating a registry release merely to silence a scan.

Do not lower severity, reset the baseline, add suppressions/exclusions, weaken a gate or rename/wrap a sink just to obtain green results. A false-positive or safe/accepted disposition needs evidence for the specific rule/advisory, version and reachable use, plus the platform's actual required review and a recorded rationale. Preserve independent technical review for consequential security classifications. Do not claim user acceptance that was not given.

When an allowlisted document or build input changes, rebuild the normal artifact and record its new identity. Do not overwrite historical seals or silently replace host pins. Verify actual installed artifact bytes, supported peer/runtime cohorts and affected host behavior where the change adds that responsibility.

## Verification and completion

1. Run the owning package's required tests, types, lint, format, builds, package/consumer checks and relevant integration/runtime matrices. Enforce the coverage completion standard above and preserve stronger checks and coverage ownership. Keep database tests disposable.
2. Obtain fresh configured Sonar and dependency analysis for the final inputs. Verify code findings, hotspot review and dependency risks explicitly; a green CI/quality gate alone is insufficient.
3. Fix all unresolved actionable in-scope code findings and dependency/security risks, including pre-existing findings and Accepted records. An evidence-backed false-positive/safe disposition must meet the review and authorization requirements above; Accepted genuine risk remains incomplete unless the user explicitly grants a task-specific exception. Identify any remaining debt explicitly and do not declare the package complete. An unavailable inventory remains a verification gap; do not label it clean.
4. Check that required gate conditions cover the intended policy, including SCA and licenses where available. Change settings only within authorization and preserve stronger existing conditions. Instructions are not a substitute for actual CI enforcement.
5. Before an authorized merge, verify the current head, required checks, unresolved review threads and the final finding inventory. After merge, inspect the default-branch analysis and disclose any pending or failed post-merge verification. Do not present a source fix as registry publication or host adoption.

Report a compact per-repository result: analyzed revision/evidence source; gate status and raw overall/new coverage counts and eligible scope; code/hotspot/dependency counts and identities; fixes or reviewed dispositions; resolved dependency/artifact versions; checks actually run; remaining risks and exact blockers. Avoid unsupported claims of zero findings or complete security.
