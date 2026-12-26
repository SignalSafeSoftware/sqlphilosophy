---
name: dependency-lifecycle-management
description: Select supported stable or LTS versions, assess end of support, and triage, apply or verify dependency upgrades, patches, security backports and Dependabot proposals across applications, packages and workspaces. Skip routine installs and unrelated code changes.
---

# Dependency lifecycle management

Follow the owner's support contract and authorized scope. Keep reviews read-only. Exclude archived and out-of-scope repositories before inspecting their contents. A change to one workspace does not authorize a fleet upgrade.

Maintain this policy in `~/.codex/skills/dependency-lifecycle-management/SKILL.md`. Keep one portable copy per repository and preserve stricter local rules in the owner's instructions.

## Select the supported line

- Inventory each affected runtime, compiler, framework, library, build tool, database, image or Action. Compare declared ranges with resolved versions, CI matrices, deployment images and actual consumers. Trace production and development paths, including transitive parents, workspaces, examples and independent lockfiles.
- Verify support dates, stable release dates, advisories and breaking changes against the maintainer's schedule, registry and release notes. Record sources and observation date. Treat missing dates as unknown. A `latest` tag, version number or successful install alone cannot establish support.
- Prefer a supported LTS line for production when offered. Otherwise choose a maintained stable release compatible with the stack. Prefer Active LTS for new Node deployments. Retain supported older lines and peer ranges that consumers rely on. Keep prereleases in isolated, explicitly requested experiments. Keep Actions on verified immutable SHAs corresponding to supported releases.
- Compare versions across relevant owners. Align shared tooling where compatible. Keep the existing team package manager pin and independent release boundaries. Check the compiler API used by generators, lint plugins and test tools separately from application compilation. Preserve required compatibility jobs.

## Decide when to update

- Give security fixes priority over routine delays. Triage exposure and exploitability immediately, expedite critical remediation and take high-severity fixes as soon as verified. Prefer a supported patched release or parent update. If none works, record affected paths, mitigation options, upstream tracking, owner and review date. Keep alerts visible.
- For routine updates, use advisory stabilization windows from the candidate's stable release date. Start with 7 days for patches, 14 for minors, 30–60 for majors and 60–90 for major framework or compiler changes. Adjust for actual risk, support deadlines, owner policy and available evidence. Treat breaking 0.x changes according to impact. Never let a waiting window prolong exposure or force an unsupported version.
- Flag end of support within 90 days for migration planning and within 30 days as urgent. Escalate unsupported production lines now. Group tightly coupled upgrades, separate unrelated majors and require explicit review of breaking changes, migration and rollback. Never auto-merge a major upgrade.
- Distinguish maintainer advisories, compatibility regressions, deprecations and service authentication failures. Use `$github-repository-health` where available for CI warnings, credentials and Dependabot coverage or alert status.

## Control each patch

- Establish the baseline revision, resolved paths, warnings and findings. Treat automated proposals as candidates for review. Prefer the smallest supported fix that covers every affected path. Separate unrelated upgrades and keep a rollback plan that avoids restoring exposure.
- For authorized changes, use the owning manager and update affected declarations and lockfiles together. Regenerate derived requirements from their source. Prefer a compatible parent update for transitive fixes. For a necessary temporary override, document the exact path, compatibility evidence, owner, expiry and removal condition. Never force an incompatible resolution.
- Preserve peer, runtime and public contracts. Where available, apply `$package-manager-standardization` for JavaScript installation and conflicts and `$dependency-isolation` for replacements or boundary changes.

## Temporary source backports

- When no compatible release resolves the issue, require independent review of the minimal diff. Record the advisory ID, exact base package and version, archive integrity, upstream commit or diff URL, local adaptations and patch digest. Preserve the original version and advisory trail.
- In Yarn 4, use `yarn patch` and `yarn patch-commit -s`. Track the diff, `patch:` manifest reference or root resolution and owning lockfile together. [Yarn applies patches](https://yarnpkg.com/features/patching) at fetch time, after dependency metadata resolution. Handle graph changes separately. Never mutate installs in `postinstall`. Independent npm installs and downstream consumers do not inherit root resolutions. Remediate and verify each affected graph and keep local patch references out of published manifests.
- Run the same regression and compatibility cases before and after, including expected matches and non-matches for matchers. On clean installs, trace every affected parent and entry point. Compare hashes of the files actually loaded with the reviewed result and identify any uncovered copies.
- Keep scanner discrepancies open for evidence-based review. A passing regression cannot close an advisory. Assign an owner and review date to track the official fix. Validate it without the backport, then remove the patch and its references, refresh locks and repeat verification.

## Verify and report

Reinstall cleanly from the candidate locks and verify resolved versions, parent paths, peer and engine requirements and the full diff. Repeat audits across production and development dependencies, including supported minimums and independent consumers. Reconcile scanner disagreements. Follow `$sonar-code-audit` where required for separate code, hotspot, coverage and dependency inventories. Missing evidence remains unknown.

Run affected lint, type, build, test, integration and CI gates. Verify packed libraries against supported consumers and persistent data changes through migration and restore. Compare warnings even on successful runs. Fix their causes without suppressions, unrelated downgrades, compatibility wrappers or weaker security, coverage or verification. Keep unresolved failures visible.

Report each decision as adopt, hold, replace or investigate. Include the owner, current and candidate versions, support and security evidence, affected consumers, remaining blockers and next review date. Distinguish local checks, hosted results and confirmed alert closure on the default branch. Preserve repository visibility and release holds. Patching grants no authority to merge, publish or deploy.
