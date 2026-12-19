# Applications and CRUD

Keep application startup, route registration, providers and layouts in the host composition layer. Group user workflows by domain. Leave access control, tenant selection, navigation, persistence and API orchestration with their designated owners.

For a course feature, list, create, edit and view routes can compose pages under `courses/pages/`. Keep a shared course form and table under `courses/components/` when both are substantial. Share create and edit fields where validation and interaction match. Keep distinct defaults, permissions, mutations, failure recovery and navigation explicit. A modal or inline operation needs no artificial route or page.

Check existing list, form and query mechanisms before extracting controllers. Preserve server pagination, sorting and filtering, URL state, pending and dirty states, cancellation and validation errors. Keep generated transport types with the contract workflow. Reuse portable behavior across administration and workspace while retaining each host's authorization and API adapters.

Verify route links, refresh and deep links, lazy loading, success and error flows, and the affected permission variants. For a shared change, exercise each affected host.
