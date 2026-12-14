"""Validate declared npm/PyPI publishing paths without credentials or network access.

This deliberately supports the fleet's inline npm commands and pinned PyPA action,
not arbitrary shell/JavaScript program analysis. Recognizable unsupported
publication syntax fails closed. Remote publisher settings are checked by verify_publishers.py.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from ruamel.yaml import YAML
from ruamel.yaml.constructor import DuplicateKeyError
from ruamel.yaml.error import YAMLError
from ruamel.yaml.tokens import AliasToken

from verify_sonar import repository_file

PYPA_ACTION = "pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086"
SCRIPTS_PATH = ".codex/skills/sonar-code-audit/scripts/"
POLICY_FILE = Path(".github/publishing-policy.json")
INVENTORY_VERIFIER = "verify_publishers.py"
SOURCE_VERIFIER = "verify_publishing.py"
LOCAL_WORKFLOWS_PREFIX = "./.github/workflows/"
SECRETS_ATTRIBUTE = "secrets."
NPM_REGISTRY_URL = "https://registry.npmjs.org"
SCRIPT_SUFFIXES = (".sh", ".js", ".mjs", ".py")
NPM_SHELL = re.compile(r"\bnpm\s+publish\b")
NPM_ARRAY = re.compile(r"[\"']npm[\"']\s*,\s*\[\s*[\"']publish[\"']")
MAX_DOCUMENT_BYTES = 1024 * 1024
NAMED_CREDENTIAL = re.compile(r"NPM_TOKEN|NODE_AUTH_TOKEN|PYPI_TOKEN|TWINE_[a-z_]+", re.IGNORECASE)
NPM_REGISTRIES = {NPM_REGISTRY_URL, f"{NPM_REGISTRY_URL}/"}
TOKEN_FALLBACK = re.compile(
    r"NPM_TOKEN|NODE_AUTH_TOKEN|PYPI_TOKEN|TWINE_PASSWORD|TWINE_USERNAME|_authToken|_auth\s*=|\bpassword\b",
    re.IGNORECASE,
)


class PolicyError(ValueError):
    """Source or policy does not satisfy the declared publishing contract."""


def mapping(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise PolicyError(f"{label}: expected a string-keyed object")
    return {str(k): v for k, v in value.items()}


def sequence(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise PolicyError(f"{label}: expected a list")
    return list(value)


def string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PolicyError(f"{label}: expected a nonempty string")
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PolicyError(message)


def keys(value: dict[str, object], expected: set[str], label: str) -> None:
    require(set(value) == expected, f"{label}: expected keys {sorted(expected)}")


def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        require(key not in result, f"duplicate key: {key}")
        result[key] = value
    return result


def read_document(root: Path, path: str) -> str:
    with repository_file(root, path) as stream:
        value = stream.read(MAX_DOCUMENT_BYTES + 1)
    require(len(value.encode("utf-8")) <= MAX_DOCUMENT_BYTES, "document exceeds one MiB limit")
    return value


def load_json(path: Path, root: Path | None = None) -> dict[str, object]:
    directory = path.parent if root is None else root
    relative = path.name if root is None else str(path)
    return mapping(
        json.loads(read_document(directory, relative), object_pairs_hook=unique_pairs), str(path)
    )


def read_workflows(root: Path) -> dict[str, dict[str, object]]:
    directory = root / ".github/workflows"
    result: dict[str, dict[str, object]] = {}
    for path in sorted(directory.iterdir()):
        if path.suffix in {".yml", ".yaml"}:
            require(not path.is_symlink(), f"workflow cannot be a symlink: {path.name}")
            contents = read_document(root, str(path.relative_to(root)))
            parser = YAML(typ="base", pure=True)
            parser.allow_duplicate_keys = False
            require(
                not any(isinstance(token, AliasToken) for token in parser.scan(contents)),
                "YAML aliases are unsupported",
            )
            try:
                loaded: object = parser.load(contents)
            except DuplicateKeyError as exc:
                raise PolicyError(f"{path.name}: duplicate YAML mapping key") from exc
            result[path.name] = mapping(loaded, path.name)
    require(bool(result), "no workflows found")
    return result


@dataclass(frozen=True)
class Publisher:
    registry: str
    package: str
    workflow: str
    job: str
    manifest: str
    caller: tuple[str, str] | None


def parse_publisher(value: object) -> Publisher:
    item = mapping(value, "workflow publisher")
    expected = {"registry", "package", "workflow", "job", "manifest"}
    keys(item, expected | ({"caller"} if "caller" in item else set()), "workflow publisher")
    registry = string(item["registry"], "registry")
    require(registry in {"npm", "pypi"}, "unsupported publisher registry")
    caller = None
    if "caller" in item:
        entry = mapping(item["caller"], "caller")
        keys(entry, {"workflow", "job"}, "caller")
        caller = (string(entry["workflow"], "caller workflow"), string(entry["job"], "caller job"))
    return Publisher(
        registry,
        string(item["package"], "package"),
        string(item["workflow"], "workflow"),
        string(item["job"], "job"),
        string(item["manifest"], "manifest"),
        caller,
    )


def jobs(workflow: dict[str, object]) -> dict[str, object]:
    return mapping(workflow.get("jobs"), "jobs")


def job_at(workflows: dict[str, dict[str, object]], workflow: str, job: str) -> dict[str, object]:
    require(workflow in workflows, f"unknown workflow: {workflow}")
    entries = jobs(workflows[workflow])
    require(job in entries, f"unknown job: {workflow}/{job}")
    return mapping(entries[job], f"{workflow}/{job}")


def steps(job: dict[str, object]) -> list[dict[str, object]]:
    return [mapping(s, "step") for s in sequence(job.get("steps"), "steps")]


def permission(job: dict[str, object], workflow: dict[str, object]) -> dict[str, object]:
    return mapping(job.get("permissions", workflow.get("permissions")), "permissions")


def needs(job: dict[str, object]) -> list[str]:
    value = job.get("needs", [])
    values = [value] if isinstance(value, str) else sequence(value, "needs")
    return [string(v, "dependency") for v in values]


def expression_operators(expression: str) -> tuple[bool, list[tuple[int, str]]]:
    """Locate top-level Boolean operators without splitting string literals."""
    tokens = re.finditer(r"'(?:''|[^'])*'|\"(?:\\.|[^\"\\])*\"|&&|\|\||[()]", expression)
    depth = 0
    operators: list[tuple[int, str]] = []
    enclosing = expression.startswith("(")
    for match in tokens:
        token = match.group()
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
            if depth == 0 and match.start() != len(expression) - 1:
                enclosing = False
        elif depth == 0 and token in {"&&", "||"}:
            operators.append((match.start(), token))
    return enclosing, operators


def mandatory_success(expression: str, gate: str) -> bool:
    """Prove a success predicate is mandatory through supported AND/OR groups."""
    expression = expression.strip().removeprefix("${{").removesuffix("}}").strip()
    enclosing, operators = expression_operators(expression)
    if enclosing and expression.endswith(")"):
        return mandatory_success(expression[1:-1], gate)
    for operator, combine in (("||", all), ("&&", any)):
        splits = [index for index, value in operators if value == operator]
        if splits:
            edges = [-2, *splits, len(expression)]
            return combine(
                mandatory_success(expression[a + 2 : b], gate) for a, b in zip(edges, edges[1:])
            )
    reference = rf"needs(?:\.{re.escape(gate)}|\[['\"]{re.escape(gate)}['\"]\])\.result"
    return bool(re.fullmatch(reference + r"\s*==\s*['\"]success['\"]", expression))


def require_gates(job: dict[str, object], gates: list[str], label: str) -> None:
    for gate in gates:
        require(gate in needs(job), f"{label}: missing dependency {gate}")
        require(
            mandatory_success(str(job.get("if", "")), gate),
            f"{label}: must explicitly require {gate} success",
        )
    require(
        str(job.get("continue-on-error", "false")).lower() == "false",
        f"{label}: continue-on-error is forbidden",
    )


def check_verification_options(words: list[str], repository: str | None) -> None:
    for option, expected in {
        "--policy": str(POLICY_FILE),
        "--inventory": ".github/trusted-publishers.json",
        "--root": ".",
    }.items():
        if option in words:
            index = words.index(option)
            require(
                words.count(option) == 1
                and index + 1 < len(words)
                and words[index + 1] == expected,
                "verification must use exact checkout paths",
            )
    index = words.index("--repository") if "--repository" in words else -1
    require(
        index >= 0 and words.count("--repository") == 1 and index + 1 < len(words),
        "verification requires one repository identity",
    )
    identity = words[index + 1]
    require(
        identity == "${{ github.repository }}"
        or identity == repository
        or (
            repository is None
            and bool(re.fullmatch(r"SignalSafeSoftware/[A-Za-z0-9_.-]+", identity))
        ),
        "verification repository identity mismatch",
    )


def check_invocation_command(
    step: dict[str, object],
    line: str,
    words: list[str],
    script: str,
    required: set[str],
    forbidden: set[str],
    repository: str | None,
) -> None:
    require(
        len(str(step.get("run", "")).strip().splitlines()) == 1,
        "verification must be an entire direct command step",
    )
    require(
        step.get("shell", "bash") == "bash",
        "verification requires the default fail-fast bash shell",
    )
    require(
        Path(words[0]).name in {"python", "python3"},
        "verification requires direct Python invocation",
    )
    require(
        "if" not in step and str(step.get("continue-on-error", "false")).lower() == "false",
        "verification step cannot skip or ignore failures",
    )
    require(
        not re.search(r"[|;&]", line) and SECRETS_ATTRIBUTE not in json.dumps(step),
        "verification step cannot bypass failures or use credentials",
    )
    require(
        required <= set(words) and not (forbidden & set(words)),
        f"{script}: missing required or forbidden CLI options",
    )
    check_verification_options(words, repository)
    require(
        not re.search(r"(?:^|\n)\s*set\s+\+e\b", str(step.get("run", ""))),
        "verification step cannot disable fail-fast",
    )


def invocation_step(
    step: dict[str, object],
    script: str,
    required: set[str],
    forbidden: set[str],
    repository: str | None,
) -> bool:
    for line in str(step.get("run", "")).splitlines():
        if SCRIPTS_PATH + script not in line:
            continue
        words = shlex.split(line, comments=True)
        if len(words) < 2 or words[1] != SCRIPTS_PATH + script:
            continue
        check_invocation_command(step, line, words, script, required, forbidden, repository)
        return True
    return False


def invocation(
    job: dict[str, object],
    script: str,
    required: set[str],
    forbidden: set[str],
    repository: str | None = None,
) -> None:
    """Validate every matching invocation before accepting the required command."""
    matched: list[bool] = []
    for step in steps(job):
        matched.append(invocation_step(step, script, required, forbidden, repository))
    require(any(matched), f"missing direct {script} verification")


def check_invocations(
    job: dict[str, object], *, inventory: bool, package: bool, repository: str
) -> None:
    require(
        str(job.get("continue-on-error", "false")).lower() == "false",
        "verification job cannot ignore failures",
    )
    if inventory:
        invocation(
            job,
            INVENTORY_VERIFIER,
            {"--policy", "--repository", "--inventory"},
            {"--configuration-only"},
            repository,
        )
    else:
        invocation(job, SOURCE_VERIFIER, {"--policy", "--repository", "--root"}, set(), repository)
        if package:
            invocation(
                job,
                INVENTORY_VERIFIER,
                {"--policy", "--repository", "--configuration-only"},
                set(),
                repository,
            )


def check_gate(
    job: dict[str, object],
    workflow: dict[str, object],
    *,
    inventory: bool,
    package: bool,
    repository: str,
) -> None:
    label = "inventory gate" if inventory else "source gate"
    require("uses" not in job, f"{label}: must be a local job")
    require(inventory or "if" not in job, "source gate: must run unconditionally")
    require(
        str(job.get("continue-on-error", "false")).lower() == "false",
        f"{label}: continue-on-error is forbidden",
    )
    require(
        permission(job, workflow) == {"contents": "read"}, f"{label}: requires only contents:read"
    )
    encoded = json.dumps(
        {"job": job, "env": workflow.get("env"), "defaults": workflow.get("defaults")}
    )
    require(
        SECRETS_ATTRIBUTE not in encoded and "secrets[" not in encoded,
        f"{label}: credentials are forbidden",
    )
    for step in steps(job):
        require(
            "if" not in step and str(step.get("continue-on-error", "false")).lower() == "false",
            f"{label}: steps cannot skip or ignore failures",
        )
        command = str(step.get("run", ""))
        require(
            not re.search(r"\|\||(?:^|\n)\s*(?:set\s+\+e|exit\s+0)\b", command),
            f"{label}: failure bypass is forbidden",
        )
    check_shell(job, workflow)
    check_invocations(job, inventory=inventory, package=package, repository=repository)


def dry_run_directories(root: Path, publishers: list[Publisher]) -> set[str]:
    directories: set[str] = set()
    for publisher in publishers:
        if publisher.registry == "npm":
            data = load_json(Path(publisher.manifest), root)
            script = mapping(data.get("scripts", {}), "npm scripts").get("publish:dry-run")
            if script is not None:
                require(
                    isinstance(script, str)
                    and script
                    in {
                        "npm pack --dry-run",
                        "npm publish --dry-run",
                        "npm publish --dry-run --ignore-scripts",
                    },
                    "unsupported publish:dry-run script body",
                )
                directories.add(str(Path(publisher.manifest).parent))
    return directories


def has_publishing_wrapper(command: str) -> bool:
    """Classify complete path tokens in one pass; exemptions apply per token."""
    return any(
        "publish" in token
        and token.endswith(SCRIPT_SUFFIXES)
        and token.rsplit("/", 1)[-1] not in {INVENTORY_VERIFIER, SOURCE_VERIFIER}
        for token in re.findall(r"[\w./-]+", command)
    )


def classify(
    job: dict[str, object],
    workflow: dict[str, object] | None = None,
    dry_runs: set[str] | None = None,
) -> str | None:
    found: set[str] = set()
    for index, step in enumerate(sequence(job.get("steps", []), "steps"), start=1):
        item = mapping(step, "step")
        label = f"step {index} ({item.get('name', 'unnamed')})"
        action = str(item.get("uses", ""))
        require(
            not ("publish" in action.lower() and "gh-action-pypi-publish" not in action.lower()),
            f"{label}: opaque or unsupported publishing action",
        )
        command = str(item.get("run", ""))
        if "publish:dry-run" in command:
            global_defaults = mapping((workflow or {}).get("defaults", {}), "defaults")
            job_defaults = mapping(job.get("defaults", global_defaults), "defaults")
            default_run = mapping(job_defaults.get("run", {}), "run defaults")
            directory = str(
                item.get("working-directory", default_run.get("working-directory", "."))
            )
            require(
                directory in (dry_runs or set()),
                f"{label}: unverified publish:dry-run script invocation",
            )
            command = re.sub(r"npm\s+run\s+publish:dry-run(?=\s*(?:&&|;|\n|$))", "", command)
        if "gh-action-pypi-publish" in action.lower():
            found.add("pypi")
        if NPM_SHELL.search(command) or NPM_ARRAY.search(command):
            found.add("npm")
        require(
            not re.search(r"\b(?:yarn|pnpm)\s+(?:npm\s+)?publish\b", command),
            f"{label}: opaque or unsupported publishing command",
        )
        require(
            not has_publishing_wrapper(command),
            f"{label}: opaque or unsupported publishing wrapper",
        )
        suspicious = re.search(r"\b(?:publish|upload)\b", command, re.IGNORECASE)
        registry = re.search(r"\b(?:npm|npx|pypi|twine|yarn|pnpm)\b", command, re.IGNORECASE)
        require(
            not (
                suspicious
                and registry
                and not (NPM_SHELL.search(command) or NPM_ARRAY.search(command))
            ),
            f"{label}: opaque or unsupported publishing command",
        )
    require(len(found) <= 1, "one job cannot publish to multiple registries")
    return next(iter(found), None)


def check_shell(job: dict[str, object], workflow: dict[str, object]) -> None:
    for defaults in (workflow.get("defaults", {}), job.get("defaults", {})):
        run = mapping(mapping(defaults, "defaults").get("run", {}), "run defaults")
        require(run.get("shell", "bash") == "bash", "custom default shell is unsupported")


def node_version(
    step: dict[str, object], job: dict[str, object], workflow: dict[str, object]
) -> str:
    version = str(mapping(step.get("with", {}), "setup-node options").get("node-version", ""))
    reference = re.fullmatch(r"\$\{\{\s*env\.([A-Za-z_]\w*)\s*}}", version)
    if reference:
        environment = {
            **mapping(workflow.get("env", {}), "workflow environment"),
            **mapping(job.get("env", {}), "job environment"),
            **mapping(step.get("env", {}), "step environment"),
        }
        version = str(environment.get(reference.group(1), ""))
    return version


def supported_npm_install(command: str) -> bool | None:
    """Distinguish unrelated commands from attempted supported npm installations."""
    if not re.match(r"^\s*npm\s+install\s+--global\b", command):
        return None
    words = shlex.split(command, comments=True)
    if words[:3] != ["npm", "install", "--global"]:
        return None
    version = re.fullmatch(r"npm@(\d+)\.(\d+)\.(\d+)", words[3]) if len(words) > 3 else None
    return len(command.strip().splitlines()) == 1 and bool(
        version and tuple(int(part) for part in version.groups()) >= (11, 5, 1)
    )


def check_toolchain(job: dict[str, object], workflow: dict[str, object] | None = None) -> None:
    node_ready = False
    npm_ready = False
    for step in steps(job):
        command = str(step.get("run", ""))
        safe = "if" not in step and str(step.get("continue-on-error", "false")).lower() == "false"
        if str(step.get("uses", "")).startswith("actions/setup-node@"):
            version = node_version(step, job, workflow or {})
            node_ready = safe and bool(re.fullmatch(r"(?:2[4-9]|[3-9]\d)(?:\.\d+){0,2}", version))
        installed = supported_npm_install(command)
        if installed is not None:
            npm_ready = safe and installed
        if NPM_SHELL.search(command) or NPM_ARRAY.search(command):
            require(
                node_ready, "npm publisher: explicit supported Node>=24 required before publish"
            )
            require(
                npm_ready,
                "npm publisher: explicitly pinned OIDC-capable npm required before publish",
            )


def check_publish_config(data: dict[str, object]) -> None:
    config = mapping(data.get("publishConfig", {}), "publishConfig")
    require(
        set(config) <= {"access", "registry", "tag", "provenance"},
        "unsupported publishConfig field; credentials are forbidden",
    )
    registry = config.get("registry", NPM_REGISTRY_URL)
    require(
        isinstance(registry, str) and registry in NPM_REGISTRIES,
        "publishConfig registry must be canonical npm",
    )
    require(config.get("access", "public") == "public", "publishConfig access must be public")
    require(
        isinstance(config.get("tag", "latest"), str)
        and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", str(config.get("tag", "latest")))),
        "publishConfig tag must be an explicit distribution tag",
    )
    require(
        type(config.get("provenance", True)) is bool, "publishConfig provenance must be boolean"
    )


def check_npmrc(root: Path) -> None:
    try:
        result = subprocess.run(
            [
                "git",
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
                "--",
                ".npmrc",
                "**/.npmrc",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except subprocess.SubprocessError as exc:
        raise PolicyError("cannot enumerate checkout-owned npm configuration") from exc
    for path in set(result.stdout.split("\0")) - {""}:
        for raw_line in read_document(root, path).splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", ";")):
                continue
            key, separator, value = line.partition("=")
            require(
                bool(separator) and bool(re.fullmatch(r"(?:@[a-z0-9_.-]+:)?registry", key.strip())),
                f"{path}: unsupported npm configuration; authentication is forbidden",
            )
            registry = value.split("#", 1)[0].split(";", 1)[0].strip()
            require(registry in NPM_REGISTRIES, f"{path}: npm registry must be canonical")


def check_manifest(root: Path, publisher: Publisher) -> None:
    if publisher.registry == "npm":
        require(publisher.manifest.endswith("package.json"), "npm manifest must be package.json")
        data = load_json(Path(publisher.manifest), root)
        check_publish_config(data)
    else:
        require(
            publisher.manifest.endswith("pyproject.toml"), "PyPI manifest must be pyproject.toml"
        )
        data = mapping(
            tomllib.loads(read_document(root, publisher.manifest)).get("project"), "Python project"
        )
    require(data.get("name") == publisher.package, "publisher package differs from source manifest")


def check_registry(job: dict[str, object], workflow: dict[str, object]) -> None:
    canonical = NPM_REGISTRY_URL
    for environment in [
        workflow.get("env", {}),
        job.get("env", {}),
        *(s.get("env", {}) for s in steps(job)),
    ]:
        for key, value in mapping(environment, "environment").items():
            require(
                key.lower() not in {"npm_config_userconfig", "npm_config_globalconfig"},
                "npm configuration-file overrides are forbidden",
            )
            require(
                key.lower() != "npm_config_registry" or value == canonical,
                "npm registry environment override forbidden",
            )
    for step in steps(job):
        options = mapping(step.get("with", {}), "action options")
        if str(step.get("uses", "")).startswith("actions/setup-node@"):
            require(
                options.get("registry-url", canonical) == canonical,
                "setup-node must target the canonical npm registry",
            )
        command = str(step.get("run", ""))
        require(
            not re.search(r"npm\s+config\s+(?:set|edit)|\.npmrc", command),
            "npm configuration/authentication writes are unsupported",
        )
        overrides = re.findall(r"--registry(?:[=\s]+|['\"]\s*,\s*['\"])([^\s'\",;]+)", command)
        require(
            all(value == canonical for value in overrides),
            "npm publish registry override forbidden",
        )


def check_publisher(job: dict[str, object], workflow: dict[str, object], registry: str) -> None:
    check_shell(job, workflow)
    require(
        isinstance(job.get("runs-on"), str)
        and bool(re.fullmatch(r"ubuntu-(?:latest|2[246]\.04)", str(job.get("runs-on")))),
        "publisher requires a supported GitHub-hosted Ubuntu runner",
    )
    require(
        permission(job, workflow).get("id-token") == "write", "publisher requires id-token:write"
    )
    require(permission(job, workflow).get("contents") == "read", "publisher requires contents:read")
    require(
        permission(job, workflow) == {"contents": "read", "id-token": "write"},
        "publisher permissions must contain only contents:read and id-token:write",
    )
    require(
        not TOKEN_FALLBACK.search(
            json.dumps(
                {"job": job, "env": workflow.get("env"), "defaults": workflow.get("defaults")}
            )
        )
        and SECRETS_ATTRIBUTE not in json.dumps(job)
        and "secrets[" not in json.dumps(job),
        "publisher credential/password fallback forbidden",
    )
    if registry == "npm":
        require(
            "environment" not in job,
            "npm publisher environment differs from approved unscoped binding",
        )
        check_registry(job, workflow)
        check_toolchain(job, workflow)
    else:
        require(job.get("environment") == "pypi", "PyPI publisher requires exact pypi environment")
        require(
            "workflow_call" not in mapping(workflow.get("on"), "workflow events"),
            "PyPI publication cannot use a reusable workflow",
        )
        publishers = [s for s in steps(job) if "gh-action-pypi-publish" in str(s.get("uses", ""))]
        require(
            len(publishers) == 1 and publishers[0].get("uses") == PYPA_ACTION,
            "PyPI publisher requires the reviewed pinned PyPA action",
        )
        options = mapping(publishers[0].get("with", {}), "PyPA options")
        require(
            not ({"password", "user", "repository-url"} & set(options)),
            "PyPI alternate authentication/repository is forbidden",
        )


def check_bindings(policy: dict[str, object], publishers: list[Publisher], repository: str) -> None:
    expected: set[tuple[str, str, str]] = set()
    for publisher in publishers:
        expected.add(
            (
                publisher.registry,
                publisher.package,
                publisher.caller[0] if publisher.caller else publisher.workflow,
            )
        )
    actual: set[tuple[str, str, str]] = set()
    for value in sequence(policy["publishers"], "publishers"):
        item = mapping(value, "registry binding")
        keys(
            item,
            {
                "registry",
                "package",
                "owner",
                "repository",
                "workflow",
                "environment",
                "permissions",
            },
            "registry binding",
        )
        require(
            item["owner"] == "SignalSafeSoftware"
            and item["repository"] == repository.split("/")[1],
            "registry binding repository mismatch",
        )
        require(
            item["environment"] == ("pypi" if item["registry"] == "pypi" else None),
            "registry binding environment mismatch",
        )
        permissions = sequence(item["permissions"], "binding permissions")
        require(
            bool(permissions) and all(isinstance(v, str) for v in permissions),
            "registry binding permissions must be explicit",
        )
        binding = (
            string(item["registry"], "binding registry"),
            string(item["package"], "binding package"),
            string(item["workflow"], "binding workflow"),
        )
        require(binding not in actual, "duplicate registry binding")
        actual.add(binding)
    require(actual == expected, "registry bindings differ from declared workflow publishers")


def check_callers(
    workflows: dict[str, dict[str, object]], publishers: list[Publisher], gates: list[str]
) -> None:
    expected = {p.caller for p in publishers if p.caller}
    actual: set[tuple[str, str]] = set()
    reusable = {p.workflow for p in publishers if p.caller}
    for filename, workflow in workflows.items():
        for name, raw in jobs(workflow).items():
            job = mapping(raw, "job")
            uses = str(job.get("uses", ""))
            if uses.removeprefix(LOCAL_WORKFLOWS_PREFIX) not in reusable:
                continue
            publish = mapping(job.get("with", {}), "workflow inputs").get("publish", "false")
            if publish == "false":
                continue
            actual.add((filename, name))
            require_gates(job, gates, f"{filename}/{name}")
            require(
                permission(job, workflow).get("id-token") == "write",
                "publishing caller must pass id-token:write",
            )
    require(actual == expected, "publishing reusable callers differ from policy")


@dataclass(frozen=True)
class WorkflowContract:
    gates: list[str]
    declared: list[str]
    publishers: list[Publisher]
    completion: dict[str, list[str]]
    non_publishing_oidc: dict[str, list[str]]


def parse_contract(policy: dict[str, object], repository: str) -> WorkflowContract:
    keys(policy, {"schemaVersion", "repository", "publishers", "workflowPolicy"}, "policy")
    require(
        type(policy["schemaVersion"]) is int and policy["schemaVersion"] == 1,
        "unsupported policy schemaVersion",
    )
    require(
        bool(re.fullmatch(r"SignalSafeSoftware/[A-Za-z0-9_.-]+", repository))
        and policy["repository"] == repository
        and "ruleatlas" not in repository.lower()
        and repository != "SignalSafeSoftware/tree-spec-learner-react",
        "policy repository mismatch",
    )
    rules = mapping(policy["workflowPolicy"], "workflowPolicy")
    keys(
        rules,
        {
            "sourceGateJob",
            "inventoryGateJob",
            "workflows",
            "publishers",
            "completionJobs",
            "nonPublishingOidcJobs",
        },
        "workflowPolicy",
    )
    gates = [string(rules[key], key) for key in ("sourceGateJob", "inventoryGateJob")]
    require(len(set(gates)) == 2, "source and inventory gates must differ")
    declared = [string(v, "workflow name") for v in sequence(rules["workflows"], "workflows")]
    require(len(set(declared)) == len(declared), "duplicate declared workflows")
    publishers = [parse_publisher(p) for p in sequence(rules["publishers"], "workflow publishers")]
    require(
        bool(publishers) or repository == "SignalSafeSoftware/data-graph",
        "eligible package requires declared publishers",
    )
    require(
        len({(p.workflow, p.job) for p in publishers}) == len(publishers),
        "duplicate workflow publisher",
    )
    completion: dict[str, list[str]] = {}
    for filename, values in mapping(rules["completionJobs"], "completionJobs").items():
        entries = [
            string(name, "completion job") for name in sequence(values, "completion job list")
        ]
        require(bool(entries), "completion job list cannot be empty")
        completion[filename] = entries
    require(bool(completion), "required completion job declarations cannot be empty")
    non_publishing_oidc = {
        filename: [string(name, "OIDC job") for name in sequence(values, "OIDC job list")]
        for filename, values in mapping(
            rules["nonPublishingOidcJobs"], "nonPublishingOidcJobs"
        ).items()
    }
    return WorkflowContract(gates, declared, publishers, completion, non_publishing_oidc)


def check_reusable(publisher: Publisher, workflows: dict[str, dict[str, object]]) -> None:
    events = mapping(workflows[publisher.workflow].get("on"), "workflow events")
    require(
        ("workflow_call" in events) == (publisher.caller is not None),
        "reusable publisher must declare its top-level caller",
    )
    if publisher.caller:
        caller_job = job_at(workflows, *publisher.caller)
        require(
            caller_job.get("uses") == LOCAL_WORKFLOWS_PREFIX + publisher.workflow,
            "publishing caller targets the wrong reusable workflow",
        )
        require(publisher.registry == "npm", "PyPI requires a direct top-level publisher")
        call = mapping(events["workflow_call"], "workflow_call")
        inputs = mapping(call.get("inputs"), "reusable inputs")
        publish_input = mapping(inputs.get("publish"), "publish input")
        require(
            publish_input.get("type") == "boolean" and publish_input.get("default") == "false",
            "reusable publish input must be boolean and default false",
        )


def check_discovered_publishers(
    root: Path, workflows: dict[str, dict[str, object]], contract: WorkflowContract
) -> None:
    expected = {(p.workflow, p.job): p for p in contract.publishers}
    actual: set[tuple[str, str]] = set()
    dry_runs = dry_run_directories(root, contract.publishers)
    for filename, workflow in workflows.items():
        for name, raw in jobs(workflow).items():
            job = mapping(raw, "job")
            try:
                registry = classify(job, workflow, dry_runs)
                if registry is None:
                    continue
                actual.add((filename, name))
                require((filename, name) in expected, f"undeclared publisher: {filename}/{name}")
                publisher = expected[(filename, name)]
                require(registry == publisher.registry, "publisher registry mismatch")
                require(
                    filename in contract.declared,
                    "publisher workflow lacks source gate declaration",
                )
                check_reusable(publisher, workflows)
                check_manifest(root, publisher)
                check_publisher(job, workflow, registry)
                require_gates(job, contract.gates, f"{filename}/{name}")
            except PolicyError as exc:
                raise PolicyError(f"{filename}/{name}: {exc}") from exc
    require(actual == set(expected), "declared publisher is absent from workflows")


def check_workflow_gates(
    workflows: dict[str, dict[str, object]], contract: WorkflowContract, repository: str
) -> None:
    for filename in contract.declared:
        require(filename in workflows, f"declared workflow absent: {filename}")
        check_gate(
            job_at(workflows, filename, contract.gates[0]),
            workflows[filename],
            inventory=False,
            package=bool(contract.publishers),
            repository=repository,
        )
    publication_workflows = {p.workflow for p in contract.publishers} | {
        p.caller[0] for p in contract.publishers if p.caller
    }
    for filename in publication_workflows:
        require(
            filename in contract.declared,
            "publishing caller workflow lacks source gate declaration",
        )
        job = job_at(workflows, filename, contract.gates[1])
        check_gate(job, workflows[filename], inventory=True, package=True, repository=repository)
        require_gates(job, [contract.gates[0]], "inventory gate")


def check_completion(
    workflows: dict[str, dict[str, object]], contract: WorkflowContract, repository: str
) -> None:
    for filename, entries in contract.completion.items():
        for name in entries:
            job = job_at(workflows, filename, name)
            check_shell(job, workflows[filename])
            check_invocations(
                job, inventory=False, package=bool(contract.publishers), repository=repository
            )


def check_oidc_scope(workflows: dict[str, dict[str, object]], contract: WorkflowContract) -> None:
    expected = {
        (filename, job) for filename, names in contract.non_publishing_oidc.items() for job in names
    }
    publishing = {(p.workflow, p.job) for p in contract.publishers}
    callers = {p.caller for p in contract.publishers if p.caller}
    registry_workflows = {p.caller[0] if p.caller else p.workflow for p in contract.publishers}
    require(
        not (expected & (publishing | callers)),
        "OIDC exceptions cannot include publishers or callers",
    )
    require(
        not any(filename in registry_workflows for filename, _ in expected),
        "OIDC exceptions cannot use a registered publishing workflow identity",
    )
    actual: set[tuple[str, str]] = set()
    for filename, workflow in workflows.items():
        require(
            not NAMED_CREDENTIAL.search(json.dumps(workflow)),
            f"{filename}: named npm/PyPI credential fallback is forbidden",
        )
        for name, raw in jobs(workflow).items():
            job = mapping(raw, "job")
            permissions = job.get("permissions", workflow.get("permissions", {}))
            require(permissions != "write-all", "unscoped write-all permissions are forbidden")
            if mapping(permissions, "permissions").get("id-token") != "write":
                continue
            if "uses" in job:
                target = str(job["uses"])
                require(
                    target.startswith(LOCAL_WORKFLOWS_PREFIX)
                    and target.removeprefix(LOCAL_WORKFLOWS_PREFIX) in workflows,
                    "OIDC reusable callers require an inspected local workflow",
                )
            elif (filename, name) not in publishing:
                actual.add((filename, name))
    require(actual == expected, "non-publishing OIDC jobs differ from the reviewed allowlist")


def verify(root: Path, policy_path: Path, repository: str) -> dict[str, object]:
    policy = load_json(policy_path, root)
    contract = parse_contract(policy, repository)
    workflows = read_workflows(root)
    check_npmrc(root)
    check_discovered_publishers(root, workflows, contract)
    check_oidc_scope(workflows, contract)
    check_workflow_gates(workflows, contract, repository)
    check_completion(workflows, contract, repository)
    check_bindings(policy, contract.publishers, repository)
    check_callers(workflows, contract.publishers, contract.gates)
    return {
        "schemaVersion": 1,
        "repository": repository,
        "status": "passed",
        "scope": "source-only",
        "workflowsChecked": len(workflows),
        "publishersChecked": len(contract.publishers),
    }


def main(
    argv: list[str] | None = None, *, out: TextIO = sys.stdout, err: TextIO = sys.stderr
) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Run from the repository root with --root . --policy .github/publishing-policy.json.",
    )
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--repository", required=True)
    args = parser.parse_args(argv)
    try:
        require(args.root == Path("."), "Run from the repository root and pass --root .")
        require(
            args.policy == POLICY_FILE,
            f"Run from the repository root and pass --policy {POLICY_FILE}",
        )
        result = verify(Path.cwd(), POLICY_FILE, args.repository)
    except (OSError, ValueError, YAMLError, RecursionError) as exc:
        print(f"Publishing source policy failed: {exc}", file=err)
        return 1
    print(json.dumps(result, sort_keys=True), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
