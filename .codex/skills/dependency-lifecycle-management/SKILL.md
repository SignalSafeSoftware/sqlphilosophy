---
name: dependency-lifecycle-management
description: Select supported stable or LTS versions, assess dependency age and end of support, or triage upgrades, security fixes and Dependabot proposals across applications, packages and workspaces. Skip routine installs and unrelated code changes.
---

# Dependency lifecycle management

Follow the owner's support contract and authorized scope. Keep reviews read-only. Exclude archived and out-of-scope repositories before inspecting their contents. A change to one workspace does not authorize a fleet upgrade.

## Select the supported line

- Inventory each affected runtime, compiler, framework, library, build tool, database, image or Action. Compare declared ranges with resolved versions, CI matrices, deployment images and actual consumers. Trace production and development paths, including transitive parents, workspaces, examples and independent lockfiles.
- Verify support dates, stable release dates, advisories and breaking changes against the maintainer's schedule, registry and release notes. Record sources and observation date. Treat missing dates as unknown. A `latest` tag, version number or successful install alone cannot establish support.
- Prefer a supported LTS line for production when offered. Otherwise choose a maintained stable release compatible with the stack. Prefer Active LTS for new Node deployments. Retain supported older lines and peer ranges that consumers rely on. Keep prereleases in isolated, explicitly requested experiments. Keep Actions on verified immutable SHAs corresponding to supported releases.
- Compare versions across relevant owners. Align shared tooling where compatible. Keep the existing team package manager pin and independent release boundaries. Check the compiler API used by generators, lint plugins and test tools separately from application compilation. Preserve required compatibility jobs.

## Decide when to update

- Give security fixes priority over routine delays. Triage exposure and exploitability immediately, expedite critical remediation and take high-severity fixes as soon as verified. Prefer a supported patched release or parent update. If none works, record affected paths, mitigation options, upstream tracking, owner and review date. Keep alerts visible.
- For routine updates, use advisory stabilization windows from the candidate's stable release date. Start with 7 days for patches, 14 for minors, 30–60 for majors and 60–90 for major framework or compiler changes. Adjust for actual risk, support deadlines, owner policy and available evidence. Treat breaking 0.x changes according to impact. Never let a waiting window prolong exposure or force an unsupported version.
- Flag end of support within 90 days for migration planning and within 30 days as urgent. Escalate unsupported production lines now. Group tightly coupled upgrades, separate unrelated majors and require explicit review of breaking changes, migration and rollback. Never auto-merge a major upgrade.
- Distinguish maintainer advisories, compatibility regressions, deprecations and service authentication failures. Route credential checks to `$github-repository-health`. Do not downgrade, force a resolution, add a wrapper, suppress a warning or weaken checks just to turn CI green.

## Verify and report

For authorized changes, use the owning manager and lockfile. Apply `$package-manager-standardization` for JavaScript installation and conflict checks where available. Compare clean reproducible installs, peer and engine requirements, complete dependency audits and warnings against the baseline. Run affected lint, type, build, test and CI gates. For libraries verify the packed artifact against supported consumers. For persistent data changes verify migration and restore before rollout.

Report each decision as adopt, hold, replace or investigate. Include the owner, current and candidate versions, support and security evidence, affected consumers, remaining blockers and next review date. Distinguish local checks from hosted results. Preserve publishing and deployment controls.
