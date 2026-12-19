# Python

Follow the owning package's import root and domain vocabulary. Keep a small library cohesive. Introduce layers only where the package has corresponding responsibilities. A wire-format library can contain parsing, models and validation without a service or persistence layer.

In a layered application, keep HTTP contracts and route registration separate from domain commands and workflows. Keep query assembly, filtering and model registration with the established repository owners. Preserve authorization, transaction scope, import-time registration and migration discovery. Avoid moving business rules into transport models or adding forwarding modules to repair cycles.

Trace dynamic imports, dependency injection, fixtures and public imports. For package moves, check discovery in the built distribution and import from an isolated installation. For application moves, verify affected routes, name resolution and test collection.
