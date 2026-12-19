---
name: code-organization
description: Choose where new code belongs or review and reorganize files, features, tests and package boundaries in applications, libraries and monorepos. Skip routine edits that leave placement and ownership unchanged.
---

# Code organization

Read the owning repository and nested package instructions first. Follow their public contracts, terminology and verification rules. An organization review is read-only unless changes are requested. Adding a file does not authorize moving neighboring code.

## Choose the owner

1. Trace the behavior from its callers to the implementation, tests and public entry points. Find the closest comparable feature and check which modules change together. In a review, identify concrete paths and dependencies before proposing moves.
2. Start with the smallest feature that owns the behavior. Keep its components, state, transformations, types, constants and tests easy to find together. Use the existing domain or feature root. A small feature can stay flat. Add role folders such as `pages/`, `components/` or `hooks/` when they clarify distinct responsibilities.
3. Keep a helper local until independent consumers share the same semantics or a defined public contract requires it. Move shared code to its narrowest common owner. Name it for the capability, such as `formatting/dates`, and avoid miscellaneous utility collections. Shared modules must not depend back on their consumers.
4. Follow local naming conventions and preserve public names. Avoid redundant private prefixes where the directory gives enough context. Do not create placeholders, mirror every directory across frameworks or split code solely to meet a file count.

## Read only the guidance relevant to this decision

- [Applications and CRUD](references/applications.md) for routes, page composition, forms and host integrations.
- [React and Angular](references/frameworks.md) for hooks, services, component ownership and framework boundaries.
- [UI libraries and themes](references/ui.md) for primitives, layouts, bridges and styles.
- [Packages and monorepos](references/packages.md) for portable TypeScript, public exports, shared tooling and package migrations.
- [Python](references/python.md) for importable modules, APIs, persistence and service boundaries.

## Verify an authorized change

Trace static, dynamic and type-only imports, registration, route discovery, assets and tests. Preserve the owner's test layout. Mirror features in a separate test tree where one exists, or colocate tests where that is the convention. Keep distinct integration coverage. Update selectors, coverage inputs and build paths when files move.

Use existing import-boundary, cycle, lint, type, test and build checks appropriate to the change. Confirm moved tests still run and coverage includes the new paths. Preserve generated-file ownership. Verify affected consumers for public moves. Report what moved, what stayed public and any unverified behavior. Claim performance improvements only with measurements. A skill guides decisions. Only implemented checks enforce them.
