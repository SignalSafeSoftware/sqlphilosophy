"""Validate reviewed registry snapshots; this command never queries a registry."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from verify_sonar import repository_file

MAX_JSON_BYTES = 1024 * 1024
MAX_EVIDENCE_LENGTH = 64 * 1024
MAX_PUBLISHERS = 256
MAX_AGE = timedelta(days=7)
FUTURE_TOLERANCE = timedelta(minutes=5)
SOURCE = "authenticated-registry-management-ui"
ARCHIVED_REPOSITORIES = frozenset({"tree-spec-learner-react"})
PUBLISHER_FIELDS = frozenset(
    {
        "registry",
        "package",
        "owner",
        "repository",
        "workflow",
        "environment",
        "permissions",
    }
)
INVENTORY_FIELDS = frozenset(
    {
        "schemaVersion",
        "repository",
        "observedAt",
        "source",
        "observer",
        "complete",
        "publishers",
    }
)
POLICY_FIELDS = frozenset({"schemaVersion", "repository", "publishers"})
NPM_PERMISSIONS = frozenset({"createPackage", "createStagedPackage", "manageDistTags"})
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
NPM_PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9_.-]*/)?[a-z0-9][a-z0-9_.-]*\Z")
WORKFLOW = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.ya?ml\Z")
TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)\Z"
)
type Binding = tuple[str, str, str, str, str, str | None, tuple[str, ...]]


class InventoryError(ValueError):
    """Reviewed publisher evidence does not satisfy the inventory policy."""


def record(value: object, label: str) -> dict[str, object]:
    """Narrow untrusted JSON objects without allowing non-string member names."""
    if not isinstance(value, dict):
        raise InventoryError(f"{label} must be an object")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise InventoryError(f"{label} must have string keys")
        result[key] = item
    return result


def text(value: object, label: str, maximum: int = 255) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise InventoryError(f"Invalid {label}")
    if value != value.strip() or any(ord(character) < 32 for character in value):
        raise InventoryError(f"Invalid {label}")
    return value


def repository_parts(repository: str) -> tuple[str, str]:
    parts = repository.split("/")
    if len(parts) != 2 or not all(NAME.fullmatch(part) for part in parts):
        raise InventoryError("Repository must be an exact owner/repository identity")
    if (
        parts[0] != "SignalSafeSoftware"
        or "ruleatlas" in parts[1].lower()
        or parts[1].lower() in ARCHIVED_REPOSITORIES
    ):
        raise InventoryError(
            "Repository is outside the eligible SignalSafeSoftware scope"
        )
    return parts[0], parts[1]


def schema(data: dict[str, object], fields: frozenset[str], label: str) -> None:
    if set(data) != fields:
        raise InventoryError(f"Unexpected or missing {label} fields")
    if type(data["schemaVersion"]) is not int or data["schemaVersion"] != 1:
        raise InventoryError(f"Unsupported {label} schemaVersion")


def observation_time(value: object, now: datetime, require_fresh: bool) -> None:
    timestamp = text(value, "observedAt")
    if not TIMESTAMP.fullmatch(timestamp):
        raise InventoryError("observedAt must be a UTC RFC3339 timestamp")
    observed = datetime.fromisoformat(timestamp)
    if now.tzinfo is None or now.utcoffset() is None:
        raise InventoryError("Verification clock must be timezone aware")
    if observed - now > FUTURE_TOLERANCE:
        raise InventoryError("Registry inventory observation is in the future")
    if require_fresh and now - observed > MAX_AGE:
        raise InventoryError(
            "Registry inventory is older than seven days; refresh the complete snapshot"
        )


def evidence(value: object, binding: Binding) -> None:
    if not isinstance(value, str) or len(value) > MAX_EVIDENCE_LENGTH:
        raise InventoryError("Invalid publisher evidence")
    url, separator, content = value.partition("\n")
    registry, package, owner, repository, workflow, environment, _ = binding
    expected_url = (
        f"https://www.npmjs.com/package/{package}/access"
        if registry == "npm"
        else f"https://pypi.org/manage/project/{package}/settings/publishing/"
    )
    if url != expected_url or not separator or not content.strip():
        raise InventoryError(
            "Evidence must include the authenticated settings URL and visible content"
        )
    # A reviewed transcription remains snapshot evidence, never proof of a live CI read.
    required = [package, owner, repository, workflow]
    if environment is not None:
        required.append(environment)
    if not all(item in content for item in required):
        raise InventoryError(
            "Publisher evidence does not describe its declared binding"
        )


def environment_value(value: object, registry: str) -> str | None:
    environment = None if value is None else text(value, "environment")
    if environment is not None and (
        not NAME.fullmatch(environment)
        or environment.lower() in {"any", "none", "null"}
    ):
        raise InventoryError("Publisher environment must be an exact constraint")
    if registry == "pypi" and environment != "pypi":
        raise InventoryError(
            "PyPI publisher must be restricted to the pypi environment"
        )
    return environment


def permissions_value(value: object, registry: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise InventoryError("Publisher permissions must be a nonempty list")
    actions = [text(item, "permission") for item in value]
    supported = NPM_PERMISSIONS if registry == "npm" else frozenset({"upload"})
    if len(set(actions)) != len(actions) or not set(actions).issubset(supported):
        raise InventoryError("Invalid or duplicate publisher permissions")
    return tuple(sorted(actions))


def publisher(
    value: object, repository: str, observed: bool
) -> tuple[Binding, str | None]:
    data = record(value, "publisher")
    required = PUBLISHER_FIELDS | ({"evidence"} if observed else set())
    allowed = required | ({"id"} if observed else set())
    if not required.issubset(data) or not set(data).issubset(allowed):
        raise InventoryError("Unexpected or missing publisher fields")
    registry = text(data["registry"], "registry")
    if registry not in {"npm", "pypi"}:
        raise InventoryError("Unsupported publisher registry")
    package = text(data["package"], "package")
    if not (NPM_PACKAGE if registry == "npm" else NAME).fullmatch(package):
        raise InventoryError("Invalid package name")
    owner, repository_name = repository_parts(repository)
    if (data["owner"], data["repository"]) != (owner, repository_name):
        raise InventoryError(
            "Publisher owner/repository differs from the eligible repository"
        )
    workflow = text(data["workflow"], "workflow")
    if not WORKFLOW.fullmatch(workflow):
        raise InventoryError("Publisher workflow must be an exact workflow filename")
    environment = environment_value(data["environment"], registry)
    permissions = permissions_value(data["permissions"], registry)
    binding = (
        registry,
        package,
        owner,
        repository_name,
        workflow,
        environment,
        permissions,
    )
    publisher_id = text(data["id"], "publisher id") if "id" in data else None
    if observed:
        evidence(data["evidence"], binding)
    return binding, publisher_id


def bindings(value: object, repository: str, observed: bool) -> set[Binding]:
    if not isinstance(value, list) or not value or len(value) > MAX_PUBLISHERS:
        raise InventoryError("Missing or excessive publisher inventory")
    result: set[Binding] = set()
    ids: set[tuple[str, str, str]] = set()
    for item in value:
        binding, publisher_id = publisher(item, repository, observed)
        if binding in result:
            raise InventoryError("Duplicate trusted publisher binding")
        result.add(binding)
        if publisher_id is not None:
            identity = (binding[0], binding[1], publisher_id)
            if identity in ids:
                raise InventoryError("Duplicate trusted publisher id for package")
            ids.add(identity)
    return result


def validate_inventory(
    expected: list[dict[str, object]],
    observed: dict[str, object],
    now: datetime,
    repository: str,
    *,
    require_fresh: bool = True,
) -> None:
    """Reject incomplete, unexpected or stale reviewed registry configurations."""
    repository_parts(repository)
    schema(observed, INVENTORY_FIELDS, "inventory")
    if observed["repository"] != repository:
        raise InventoryError("Inventory repository does not match the checkout")
    if observed["source"] != SOURCE or observed["complete"] is not True:
        raise InventoryError(
            "A complete authenticated registry-management observation is required"
        )
    text(observed["observer"], "observer")
    observation_time(observed["observedAt"], now, require_fresh)
    expected_bindings = bindings(expected, repository, False)
    observed_bindings = bindings(observed["publishers"], repository, True)
    if expected_bindings != observed_bindings:
        raise InventoryError(
            "Observed trusted publishers do not exactly match the reviewed policy"
        )


def json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InventoryError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def invalid_constant(value: str) -> object:
    raise InventoryError(f"Unsupported JSON constant: {value}")


def load_json(path: str) -> dict[str, object]:
    with repository_file(Path.cwd(), path) as stream:
        contents = stream.read(MAX_JSON_BYTES + 1)
    if len(contents.encode("utf-8")) > MAX_JSON_BYTES:
        raise InventoryError("Publisher JSON exceeds the one MiB limit")
    value: object = json.loads(
        contents, object_pairs_hook=json_object, parse_constant=invalid_constant
    )
    return record(value, "JSON document")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--configuration-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        policy = load_json(args.policy)
        allowed = POLICY_FIELDS | (
            {"workflowPolicy"} if "workflowPolicy" in policy else set()
        )
        schema(policy, allowed, "policy")
        if policy["repository"] != args.repository:
            raise InventoryError("Policy repository does not match the checkout")
        raw_publishers = policy["publishers"]
        if not isinstance(raw_publishers, list):
            raise InventoryError("Policy publishers must be a list")
        expected = [record(item, "policy publisher") for item in raw_publishers]
        validate_inventory(
            expected,
            load_json(args.inventory),
            datetime.now(UTC),
            args.repository,
            require_fresh=not args.configuration_only,
        )
    except (OSError, ValueError) as error:
        print(f"Trusted publisher verification failed: {error}", file=sys.stderr)
        return 1
    if args.configuration_only:
        print(
            "Registry snapshot configuration passed; freshness not checked; no live registry read"
        )
    else:
        print("Fresh reviewed registry snapshot passed; no live registry read")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
