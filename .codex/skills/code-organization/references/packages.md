# Packages and monorepos

Apply the same ownership rules to a standalone package and a workspace member. Separate independent public contracts from internal file placement. Preserve pure specifications, including TreeSpec, without introducing dependencies on UI frameworks, editors, hosts or persistence. Pure TypeScript contracts and transformations can stay with their domain. Extract a separate core only for a concrete portability or reuse need.

Keep build-only utilities shared by multiple packages in repository tooling when the build environment provides it. Verify isolated builds, package archives and installed consumers. Avoid runtime imports from sibling source trees. Keep package dependencies explicit and preserve independent release and publisher boundaries.

For an authorized internal move, trace package exports, emitted declarations, runtime files, test mocks and documented consumer imports. Preserve an existing public subpath by mapping it directly to the new owning output where supported. Avoid forwarding files, catch-all barrels and speculative entry points. Check both runtime and type resolution. Keep CSS and registration side effects accurate.

Use one repository-level skill copy for a monorepo and retain local package instructions for actual exceptions. During migration, reconcile inherited guidance before removing redundant copies. Verify changed-package selection includes downstream consumers and that shared tooling changes trigger all affected checks.
