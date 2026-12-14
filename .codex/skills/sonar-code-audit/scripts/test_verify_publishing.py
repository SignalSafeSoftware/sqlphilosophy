"""Regression contracts for credential-free publishing source verification."""

from __future__ import annotations

import copy
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from ruamel.yaml import YAML

import verify_publishing as checker

REPOSITORY = "SignalSafeSoftware/example"
SOURCE = (
    "python .codex/skills/sonar-code-audit/scripts/verify_publishing.py "
    "--root . --policy .github/publishing-policy.json --repository '${{ github.repository }}'"
)
INVENTORY = (
    "python .codex/skills/sonar-code-audit/scripts/verify_publishers.py "
    "--policy .github/publishing-policy.json --inventory .github/trusted-publishers.json "
    "--repository '${{ github.repository }}'"
)
SOURCE_GATES = ["publishing-policy", "publishing-inventory"]
GATED = (
    "needs.publishing-policy.result == 'success' && "
    "needs.publishing-inventory.result == 'success' && startsWith(github.ref, 'refs/tags/v')"
)


def dump_workflow(workflow: dict[str, object]) -> str:
    output = io.StringIO()
    parser = YAML(typ="safe", pure=True)
    parser.default_flow_style = False
    parser.dump(workflow, output)
    return output.getvalue()


def source_steps(package: bool = True) -> list[dict[str, object]]:
    result: list[dict[str, object]] = [{"run": SOURCE}]
    if package:
        result.append({"run": INVENTORY + " --configuration-only"})
    return result


def gate_jobs() -> dict[str, object]:
    return {
        "publishing-policy": {"steps": source_steps()},
        "publishing-inventory": {
            "needs": "publishing-policy",
            "if": "needs.publishing-policy.result == 'success'",
            "steps": [{"run": INVENTORY}],
        },
        "checks": {"steps": source_steps() + [{"run": "npm ci --ignore-scripts"}]},
    }


def npm_job() -> dict[str, object]:
    return {
        "needs": SOURCE_GATES + ["checks"],
        "if": GATED,
        "permissions": {"contents": "read", "id-token": "write"},
        "runs-on": "ubuntu-latest",
        "steps": [
            {"uses": "actions/setup-node@v7", "with": {"node-version": "24"}},
            {"run": "npm install --global npm@11.21.2 --ignore-scripts"},
            {"run": "npm publish ./release.tgz --ignore-scripts --access public"},
        ],
    }


def npm_policy() -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "repository": REPOSITORY,
        "publishers": [
            {
                "registry": "npm",
                "package": "@signalsafe/example",
                "owner": "SignalSafeSoftware",
                "repository": "example",
                "workflow": "ci.yml",
                "environment": None,
                "permissions": ["createPackage", "createStagedPackage"],
            }
        ],
        "workflowPolicy": {
            "sourceGateJob": "publishing-policy",
            "inventoryGateJob": "publishing-inventory",
            "workflows": ["ci.yml"],
            "completionJobs": {"ci.yml": ["checks"]},
            "nonPublishingOidcJobs": {},
            "publishers": [
                {
                    "registry": "npm",
                    "package": "@signalsafe/example",
                    "workflow": "ci.yml",
                    "job": "publish",
                    "manifest": "package.json",
                }
            ],
        },
    }


class Fixture:
    """Temporary workflow repository; fixtures never execute publishing commands."""

    def __init__(self, root: Path) -> None:
        self.root = root
        subprocess.run(["git", "init", "--quiet", str(root)], check=True, capture_output=True)
        self.policy = npm_policy()
        self.workflows: dict[str, dict[str, object]] = {
            "ci.yml": {
                "on": {"push": {}, "pull_request": {}},
                "permissions": {"contents": "read"},
                "jobs": {**gate_jobs(), "publish": npm_job()},
            }
        }

    def job(self, workflow: str = "ci.yml", name: str = "publish") -> dict[str, object]:
        return checker.mapping(
            checker.mapping(self.workflows[workflow]["jobs"], "jobs")[name], "job"
        )

    def replace_job(
        self, value: dict[str, object], workflow: str = "ci.yml", name: str = "publish"
    ) -> None:
        checker.mapping(self.workflows[workflow]["jobs"], "jobs")
        entries = dict(checker.mapping(self.workflows[workflow]["jobs"], "jobs"))
        entries[name] = value
        self.workflows[workflow]["jobs"] = entries

    def rules(self) -> dict[str, object]:
        return checker.mapping(self.policy["workflowPolicy"], "rules")

    def replace_rules(self, **values: object) -> None:
        self.policy["workflowPolicy"] = {**self.rules(), **values}

    def write(self) -> Path:
        directory = self.root / ".github/workflows"
        directory.mkdir(parents=True, exist_ok=True)
        for name, workflow in self.workflows.items():
            (directory / name).write_text(dump_workflow(workflow))
        (self.root / "package.json").write_text('{"name":"@signalsafe/example"}')
        (self.root / "pyproject.toml").write_text('[project]\nname = "example"\n')
        path = self.root / ".github/publishing-policy.json"
        path.write_text(json.dumps(self.policy))
        return path

    def verify(self) -> dict[str, object]:
        return checker.verify(self.root, self.write(), str(self.policy["repository"]))


class SourcePolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.fixture = Fixture(Path(self.directory.name))

    @staticmethod
    def change_cases(
        values: list[tuple[dict[str, object], str]],
    ) -> list[tuple[dict[str, object], str]]:
        return values

    def assert_invalid(self, message: str = "") -> None:
        with self.assertRaisesRegex(checker.PolicyError, message):
            self.fixture.verify()

    def test_npm_and_cli(self) -> None:
        result = self.fixture.verify()
        self.assertEqual(result["publishersChecked"], 1)
        out, err = io.StringIO(), io.StringIO()
        self.fixture.write()
        with chdir(self.fixture.root):
            cli_result = checker.main(
                [
                    "--root",
                    ".",
                    "--policy",
                    ".github/publishing-policy.json",
                    "--repository",
                    REPOSITORY,
                ],
                out=out,
                err=err,
            )
        self.assertEqual(cli_result, 0)
        self.assertEqual(json.loads(out.getvalue())["scope"], "source-only")
        self.assertEqual(err.getvalue(), "")
        with patch.object(checker, "verify", side_effect=OSError("unreadable")):
            self.assertEqual(
                checker.main(
                    [
                        "--root",
                        ".",
                        "--policy",
                        ".github/publishing-policy.json",
                        "--repository",
                        REPOSITORY,
                    ],
                    out=out,
                    err=err,
                ),
                1,
            )
        self.assertIn("unreadable", err.getvalue())

    def test_slide_array_command_and_unrelated_sonar_credentials(self) -> None:
        job = self.fixture.job()
        job["steps"] = [
            {"uses": "actions/setup-node@v7", "with": {"node-version": "24.4.1"}},
            {"run": "npm install --global npm@11.21.2 --ignore-scripts"},
            {"run": "execFileSync('npm', ['publish', archive, '--ignore-scripts']);"},
        ]
        self.fixture.replace_job(job)
        self.fixture.replace_job(
            {
                "steps": source_steps()
                + [{"run": "python scan.py", "env": {"SONAR_TOKEN": "${{ secrets.SONAR_TOKEN }}"}}]
            },
            name="checks",
        )
        self.assertEqual(self.fixture.verify()["status"], "passed")

    def test_pypi(self) -> None:
        self.make_pypi()
        self.assertEqual(self.fixture.verify()["status"], "passed")
        for change, message in self.change_cases(
            [
                ({"environment": "Any"}, "exact pypi"),
                (
                    {"steps": [{"uses": "pypa/gh-action-pypi-publish@release/v1"}]},
                    "reviewed pinned",
                ),
                (
                    {
                        "steps": [
                            {
                                "uses": checker.PYPA_ACTION,
                                "with": {"repository-url": "https://test.pypi.org"},
                            }
                        ]
                    },
                    "alternate",
                ),
                (
                    {"steps": [{"uses": checker.PYPA_ACTION}, {"uses": checker.PYPA_ACTION}]},
                    "reviewed pinned",
                ),
            ]
        ):
            with self.subTest(change=change):
                original = self.fixture.job()
                self.fixture.replace_job({**original, **change})
                self.assert_invalid(message)
                self.fixture.replace_job(original)

    def make_pypi(self) -> None:
        self.fixture.policy["publishers"] = [
            {
                "registry": "pypi",
                "package": "example",
                "owner": "SignalSafeSoftware",
                "repository": "example",
                "workflow": "ci.yml",
                "environment": "pypi",
                "permissions": ["upload"],
            }
        ]
        self.fixture.replace_rules(
            publishers=[
                {
                    "registry": "pypi",
                    "package": "example",
                    "workflow": "ci.yml",
                    "job": "publish",
                    "manifest": "pyproject.toml",
                }
            ]
        )
        self.fixture.replace_job(
            {
                "needs": SOURCE_GATES,
                "if": GATED,
                "permissions": {"contents": "read", "id-token": "write"},
                "runs-on": "ubuntu-latest",
                "environment": "pypi",
                "steps": [{"uses": checker.PYPA_ACTION}],
            }
        )

    def test_reusable_npm_call_graph(self) -> None:
        self.make_reusable()
        self.assertEqual(self.fixture.verify()["publishersChecked"], 1)
        caller = self.fixture.job(name="release")
        self.fixture.replace_job({**caller, "permissions": {"contents": "read"}}, name="release")
        self.assert_invalid("pass id-token")
        self.fixture.replace_job(caller, name="release")
        self.fixture.replace_job({**caller, "with": {"publish": "false"}}, name="release")
        self.assert_invalid("callers differ")

    def make_reusable(self) -> None:
        self.fixture.workflows["typescript.yml"] = copy.deepcopy(self.fixture.workflows["ci.yml"])
        self.fixture.workflows["typescript.yml"]["on"] = {
            "workflow_call": {"inputs": {"publish": {"type": "boolean", "default": "false"}}}
        }
        entries = checker.mapping(self.fixture.workflows["ci.yml"]["jobs"], "jobs")
        del entries["publish"]
        entries["release"] = {
            "uses": "./.github/workflows/typescript.yml",
            "with": {"publish": "true"},
            "needs": SOURCE_GATES,
            "if": GATED,
            "permissions": {"contents": "read", "id-token": "write"},
            "runs-on": "ubuntu-latest",
        }
        entries["no-publish"] = {
            "uses": "./.github/workflows/typescript.yml",
            "with": {"publish": "false"},
        }
        self.fixture.workflows["ci.yml"]["jobs"] = entries
        self.fixture.replace_rules(
            workflows=["ci.yml", "typescript.yml"],
            publishers=[
                {
                    "registry": "npm",
                    "package": "@signalsafe/example",
                    "workflow": "typescript.yml",
                    "job": "publish",
                    "manifest": "package.json",
                    "caller": {"workflow": "ci.yml", "job": "release"},
                }
            ],
        )

    def test_reusable_boundaries(self) -> None:
        self.make_reusable()
        original = self.fixture.job(name="release")
        self.fixture.replace_job(
            {**original, "uses": "./.github/workflows/wrong.yml"}, name="release"
        )
        self.assert_invalid("wrong reusable")
        self.fixture.replace_job(original, name="release")
        self.fixture.workflows["typescript.yml"]["on"] = {
            "workflow_call": {"inputs": {"publish": {"type": "boolean", "default": "true"}}}
        }
        self.assert_invalid("default false")

    def test_datagraph_does_not_need_registry_inventory(self) -> None:
        self.fixture.policy["repository"] = "SignalSafeSoftware/data-graph"
        self.fixture.policy["publishers"] = []
        self.fixture.replace_rules(publishers=[], workflows=[])
        self.fixture.workflows["ci.yml"]["jobs"] = {
            "checks": {"steps": source_steps(False)},
            "container": {
                "steps": [
                    {
                        "uses": "docker/build-push-action@sha",
                        "with": {"password": "${{ secrets.GITHUB_TOKEN }}"},
                    }
                ]
            },
        }
        self.assertEqual(self.fixture.verify()["publishersChecked"], 0)
        self.fixture.replace_job(npm_job())
        self.assert_invalid("undeclared publisher")

    def test_policy_schema_and_binding_failures(self) -> None:
        mutations: list[tuple[str, object, str]] = [
            ("schemaVersion", True, "schemaVersion"),
            ("repository", "OtherOrg/example", "repository mismatch"),
            ("publishers", [], "bindings differ"),
            ("publishers", [{"registry": "npm"}], "expected keys"),
        ]
        for key, value, message in mutations:
            with self.subTest(key=key, value=value):
                original = self.fixture.policy[key]
                self.fixture.policy[key] = value
                self.assert_invalid(message)
                self.fixture.policy[key] = original
        binding = checker.mapping(
            checker.sequence(self.fixture.policy["publishers"], "pub")[0], "binding"
        )
        for key, value, message in [
            ("owner", "SomeoneElse", "repository mismatch"),
            ("environment", "Any", "environment mismatch"),
            ("permissions", [], "permissions must be explicit"),
            ("permissions", [1], "permissions must be explicit"),
        ]:
            with self.subTest(key=key):
                self.fixture.policy["publishers"] = [{**binding, key: value}]
                self.assert_invalid(message)
        self.fixture.policy["publishers"] = [binding, binding]
        self.assert_invalid("duplicate registry")

    def test_workflow_contract_failures(self) -> None:
        original = self.fixture.rules()
        cases: list[tuple[dict[str, object], str]] = [
            ({"inventoryGateJob": "publishing-policy"}, "must differ"),
            ({"workflows": ["ci.yml", "ci.yml"]}, "duplicate declared"),
            ({"workflows": []}, "lacks source gate"),
            ({"workflows": ["ci.yml", "absent.yml"]}, "workflow absent"),
            ({"publishers": []}, "eligible package requires"),
            (
                {
                    "publishers": [
                        {
                            "registry": "npm",
                            "package": "x",
                            "workflow": "ci.yml",
                            "job": "absent",
                            "manifest": "package.json",
                        }
                    ]
                },
                "undeclared publisher",
            ),
            (
                {"publishers": checker.sequence(original["publishers"], "publishers") * 2},
                "duplicate workflow",
            ),
            ({"completionJobs": {}}, "cannot be empty"),
            ({"completionJobs": {"ci.yml": []}}, "cannot be empty"),
            ({"completionJobs": {"absent.yml": ["checks"]}}, "unknown workflow"),
            ({"completionJobs": {"ci.yml": ["absent"]}}, "unknown job"),
        ]
        for change, message in cases:
            with self.subTest(change=change):
                self.fixture.policy["workflowPolicy"] = {**original, **change}
                self.assert_invalid(message)
        self.fixture.policy["workflowPolicy"] = original
        job = self.fixture.job()
        job["steps"] = [{"run": "npm ci"}]
        self.fixture.replace_job(job)
        self.assert_invalid("publisher is absent")

    def test_publication_failures(self) -> None:
        original = self.fixture.job()
        cases: list[tuple[dict[str, object], str]] = [
            ({"permissions": {"contents": "read"}}, "id-token"),
            ({"permissions": {"contents": "write", "id-token": "write"}}, "contents:read"),
            ({"env": {"NODE_AUTH_TOKEN": "${{ secrets.NPM_TOKEN }}"}}, "fallback"),
            ({"environment": "npm"}, "environment differs"),
            ({"needs": "checks"}, "missing dependency"),
            ({"if": "always() || " + GATED}, "explicitly require"),
            ({"continue-on-error": "true"}, "continue-on-error"),
            ({"steps": [{"run": "npm publish"}]}, "Node"),
            (
                {
                    "steps": [
                        {"uses": "actions/setup-node@v7", "with": {"node-version": "24"}},
                        {"run": "npm publish"},
                    ]
                },
                "pinned OIDC",
            ),
        ]
        for change, message in cases:
            with self.subTest(change=change):
                self.fixture.replace_job({**original, **change})
                self.assert_invalid(message)
        self.fixture.replace_job(
            {**original, "steps": [{"run": "npm publish"}, {"uses": checker.PYPA_ACTION}]}
        )
        self.assert_invalid("multiple registries")

    def test_opaque_commands_fail_closed(self) -> None:
        for command in [
            "python -m twine upload dist/*",
            "npm run publish",
            "yarn npm publish",
            "pnpm publish",
        ]:
            with self.subTest(command=command):
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "unsupported",
                    checker.classify,
                    {"steps": [{"run": command}]},
                )

    def test_source_gate_and_completion_invocation_failures(self) -> None:
        original = self.fixture.job(name="publishing-policy")
        for change, message in self.change_cases(
            [
                ({"uses": "./.github/workflows/opaque.yml"}, "local job"),
                ({"if": "false"}, "unconditionally"),
                ({"continue-on-error": "true"}, "continue-on-error"),
                ({"permissions": {"contents": "write"}}, "only contents"),
                ({"env": {"TOKEN": "${{ secrets.READ_TOKEN }}"}}, "credentials"),
                ({"steps": [{"if": "false", "run": SOURCE}]}, "cannot skip"),
                ({"steps": [{"run": SOURCE + " || true"}]}, "bypass"),
                ({"steps": [{"run": "set +e\n" + SOURCE}]}, "bypass"),
            ]
        ):
            with self.subTest(change=change):
                self.fixture.replace_job({**original, **change}, name="publishing-policy")
                self.assert_invalid(message)
        self.fixture.replace_job(original, name="publishing-policy")
        self.fixture.replace_job({"steps": [{"run": "echo " + SOURCE}]}, name="checks")
        self.assert_invalid("missing direct")

    def test_invocation_failure_modes(self) -> None:
        for step, message in [
            (
                {
                    "run": "node "
                    + checker.SCRIPTS_PATH
                    + "verify_publishing.py --root . --policy x --repository x"
                },
                "direct Python",
            ),
            ({"if": "false", "run": SOURCE}, "cannot skip"),
            ({"run": SOURCE + "; true"}, "bypass"),
            ({"run": SOURCE.replace("--root", "--wrong")}, "CLI options"),
        ]:
            with self.subTest(step=step):
                self.assertRaisesRegex(
                    checker.PolicyError,
                    message,
                    checker.invocation,
                    {"steps": [step]},
                    "verify_publishing.py",
                    {"--root"},
                    set(),
                )
        inventory = self.fixture.job(name="publishing-inventory")
        self.fixture.replace_job(
            {**inventory, "steps": [{"run": INVENTORY + " --configuration-only"}]},
            name="publishing-inventory",
        )
        self.assert_invalid("CLI options")

    def test_readers_reject_duplicates_and_non_workflow_inputs(self) -> None:
        path = self.fixture.write()
        path.write_text('{"schemaVersion":1,"schemaVersion":1}')
        self.assertRaisesRegex(checker.PolicyError, "duplicate", checker.load_json, path)
        workflow = self.fixture.root / ".github/workflows/ci.yml"
        workflow.write_text("on: push\non: pull_request\n")
        self.assertRaisesRegex(
            checker.PolicyError, "duplicate", checker.read_workflows, self.fixture.root
        )
        workflow.unlink()
        (workflow.parent / "README.md").write_text("not YAML")
        self.assertRaisesRegex(
            checker.PolicyError, "no workflows", checker.read_workflows, self.fixture.root
        )
        workflow.symlink_to(path)
        self.assertRaisesRegex(
            checker.PolicyError, "symlink", checker.read_workflows, self.fixture.root
        )
        self.assertRaises(checker.PolicyError, checker.mapping, {1: "x"}, "object")
        self.assertRaises(checker.PolicyError, checker.mapping, [], "object")
        self.assertRaises(checker.PolicyError, checker.sequence, {}, "list")
        self.assertRaises(checker.PolicyError, checker.string, "", "name")
        self.assertRaises(checker.PolicyError, checker.string, 1, "name")
        self.assertRaises(
            checker.PolicyError,
            checker.parse_publisher,
            {
                "registry": "ghcr",
                "package": "x",
                "workflow": "x",
                "job": "y",
                "manifest": "package.json",
            },
        )
        self.assertRaises(
            checker.PolicyError,
            checker.parse_publisher,
            {
                "registry": "npm",
                "package": "x",
                "workflow": "x",
                "job": "y",
                "manifest": "package.json",
                "caller": {"job": "x"},
            },
        )
        self.assertEqual(checker.needs({}), [])
        self.assertEqual(checker.needs({"needs": "checks"}), ["checks"])

    def test_cli_entrypoint(self) -> None:
        with (
            patch.object(
                sys,
                "argv",
                [
                    "verify_publishing.py",
                    "--root",
                    ".",
                    "--policy",
                    "missing",
                    "--repository",
                    REPOSITORY,
                ],
            ),
            patch("sys.stderr", io.StringIO()),
        ):
            script = str(Path(checker.__file__))
            with self.assertRaises(SystemExit) as caught:
                runpy.run_path(script, run_name="__main__")
        self.assertEqual(caught.exception.code, 1)

    def test_publisher_registry_target_is_canonical(self) -> None:
        original = self.fixture.job()
        for change, message in self.change_cases(
            [
                ({"env": {"NPM_CONFIG_REGISTRY": "https://other.invalid"}}, "environment override"),
                ({"runs-on": "self-hosted"}, "GitHub-hosted"),
                ({"defaults": {"run": {"shell": "python"}}}, "custom default shell"),
            ]
        ):
            with self.subTest(change=change):
                self.fixture.replace_job({**original, **change})
                self.assert_invalid(message)
        self.fixture.replace_job(original)
        self.fixture.workflows["ci.yml"]["env"] = {
            "npm_config_registry": "https://registry.npmjs.org",
            "CI": "true",
        }
        self.assertEqual(self.fixture.verify()["status"], "passed")
        for command in [
            "npm publish --registry=https://other.invalid",
            "npm config set registry https://other.invalid",
            "echo token > .npmrc",
        ]:
            with self.subTest(command=command):
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "registry|configuration",
                    checker.check_registry,
                    {"steps": [{"run": command}]},
                    {},
                )
        self.assertRaisesRegex(
            checker.PolicyError,
            "canonical npm",
            checker.check_registry,
            {
                "steps": [
                    {
                        "uses": "actions/setup-node@v7",
                        "with": {"registry-url": "https://other.invalid"},
                    }
                ]
            },
            {},
        )
        checker.check_registry(
            {"steps": [{"run": "npm publish --registry https://registry.npmjs.org"}]}, {}
        )

    def test_inherited_credentials_and_shell_bypasses(self) -> None:
        self.fixture.workflows["ci.yml"]["env"] = {
            "NODE_AUTH_TOKEN": "${{ secrets.REGISTRY_TOKEN }}"
        }
        self.assert_invalid("fallback")
        del self.fixture.workflows["ci.yml"]["env"]
        self.fixture.workflows["ci.yml"]["defaults"] = {"run": {"shell": "python"}}
        self.assert_invalid("custom default shell")
        del self.fixture.workflows["ci.yml"]["defaults"]
        gate = self.fixture.job(name="publishing-policy")
        self.fixture.replace_job(
            {**gate, "steps": [{"run": "if false; then\n" + SOURCE + "\nfi"}]},
            name="publishing-policy",
        )
        self.assert_invalid("entire direct")
        self.fixture.replace_job(
            {**gate, "steps": [{"shell": "python", "run": SOURCE}]}, name="publishing-policy"
        )
        self.assert_invalid("bash shell")
        self.assertRaisesRegex(
            checker.PolicyError,
            "credentials",
            checker.check_gate,
            gate,
            {
                "permissions": {"contents": "read"},
                "env": {"SONAR_TOKEN": "${{ secrets.SONAR_TOKEN }}"},
            },
            inventory=False,
            package=True,
            repository=REPOSITORY,
        )

    def test_toolchain_must_execute_before_publish(self) -> None:
        original = checker.steps(npm_job())
        for values in [
            [{**original[0], "if": "false"}, *original[1:]],
            [original[0], {"run": "# npm install --global npm@11.21.2"}, original[2]],
            [original[0], original[2], original[1]],
            [original[0], {"run": "npm install --global"}, original[2]],
            [original[0], {"run": "npm install --global npm@11.5.0"}, original[2]],
        ]:
            with self.subTest(values=values):
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "required before publish",
                    checker.check_toolchain,
                    {"steps": values},
                )
        checker.check_toolchain({"steps": [{"run": "npm pack"}, {"run": "const quote = /'/;"}]})
        checker.invocation(
            {"steps": [{"run": "const quote = /'/;"}, {"run": SOURCE}]},
            "verify_publishing.py",
            {"--root", "--repository"},
            set(),
            REPOSITORY,
        )

    def test_gate_exact_checkout_paths_and_identity(self) -> None:
        for command in [
            SOURCE.replace("--root .", "--root other"),
            SOURCE + " --root .",
            SOURCE.replace("--policy .github/publishing-policy.json", "--policy fake.json"),
            SOURCE.replace("${{ github.repository }}", "SignalSafeSoftware/wrong"),
            SOURCE.replace("--repository '${{ github.repository }}'", "--repository"),
        ]:
            with self.subTest(command=command):
                self.assertRaises(
                    checker.PolicyError,
                    checker.invocation,
                    {"steps": [{"run": command}]},
                    "verify_publishing.py",
                    {"--root", "--policy", "--repository"},
                    set(),
                    REPOSITORY,
                )
        checker.invocation(
            {"steps": [{"run": SOURCE.replace("${{ github.repository }}", REPOSITORY)}]},
            "verify_publishing.py",
            {"--root", "--policy", "--repository"},
            set(),
            REPOSITORY,
        )
        self.assertRaisesRegex(
            checker.PolicyError,
            "entire direct",
            checker.invocation,
            {"steps": [{"run": "set +e\n" + SOURCE}]},
            "verify_publishing.py",
            {"--root"},
            set(),
        )

    def test_package_manifest_identity(self) -> None:
        path = self.fixture.write()
        (self.fixture.root / "package.json").write_text('{"name":"@signalsafe/wrong"}')
        self.assertRaisesRegex(
            checker.PolicyError,
            "source manifest",
            checker.verify,
            self.fixture.root,
            path,
            REPOSITORY,
        )
        self.assertRaisesRegex(
            checker.PolicyError,
            "package.json",
            checker.check_manifest,
            self.fixture.root,
            checker.Publisher("npm", "x", "ci.yml", "publish", "wrong.json", None),
        )
        self.assertRaisesRegex(
            checker.PolicyError,
            "pyproject.toml",
            checker.check_manifest,
            self.fixture.root,
            checker.Publisher("pypi", "x", "ci.yml", "publish", "wrong.toml", None),
        )
        self.make_pypi()
        path = self.fixture.write()
        (self.fixture.root / "pyproject.toml").write_text('[project]\nname="other"\n')
        self.assertRaisesRegex(
            checker.PolicyError,
            "source manifest",
            checker.verify,
            self.fixture.root,
            path,
            REPOSITORY,
        )

    def test_out_of_scope_and_unsupported_new_paths(self) -> None:
        for repository in [
            "SignalSafeSoftware/ruleatlas-ui",
            "SignalSafeSoftware/tree-spec-learner-react",
        ]:
            with self.subTest(repository=repository):
                self.fixture.policy["repository"] = repository
                self.assert_invalid("repository mismatch")
        self.assertRaisesRegex(
            checker.PolicyError,
            "publishing action",
            checker.classify,
            {"steps": [{"uses": "unreviewed/npm-publish@v1"}]},
        )
        self.assertRaisesRegex(
            checker.PolicyError,
            "publishing wrapper",
            checker.classify,
            {"steps": [{"run": "node scripts/publish.js"}]},
        )

    def test_document_bounds_symlink_parents_and_aliases(self) -> None:
        path = self.fixture.write()
        path.write_text(" " * (checker.MAX_DOCUMENT_BYTES + 1))
        self.assertRaisesRegex(checker.PolicyError, "MiB", checker.load_json, path)
        workflow = self.fixture.root / ".github/workflows/ci.yml"
        workflow.write_text("on: &events [push]\njobs: *events\n")
        self.assertRaisesRegex(
            checker.PolicyError, "aliases", checker.read_workflows, self.fixture.root
        )
        directory = workflow.parent
        directory.rename(directory.with_name("hidden"))
        directory.symlink_to(directory.with_name("hidden"), target_is_directory=True)
        self.assertRaises(OSError, checker.read_workflows, self.fixture.root)

    def test_producer_failure_cannot_be_ignored_and_yaml_on_is_preserved(self) -> None:
        checks = self.fixture.job(name="checks")
        self.fixture.replace_job({**checks, "continue-on-error": "true"}, name="checks")
        self.assert_invalid("job cannot ignore failures")
        self.fixture.replace_job(checks, name="checks")
        path = self.fixture.write()
        workflow = path.parent / "workflows/ci.yml"
        workflow.write_text(workflow.read_text().replace("'on':", "on:"))
        self.assertEqual(checker.verify(self.fixture.root, path, REPOSITORY)["status"], "passed")
        self.assertIn("on", checker.read_workflows(self.fixture.root)["ci.yml"])
        publisher = self.fixture.job()
        self.fixture.replace_job(
            {
                **publisher,
                "permissions": {"contents": "read", "id-token": "write", "pull-requests": "write"},
            }
        )
        self.assert_invalid("only contents")
        self.fixture.replace_job(
            {**publisher, "env": {"NPM_CONFIG_USERCONFIG": "/tmp/credentials"}}
        )
        self.assert_invalid("configuration-file")

    def test_static_node_environment_and_unresolved_values(self) -> None:
        job = npm_job()
        values = checker.steps(job)
        values[0]["with"] = {"node-version": "${{ env.PUBLISH_NODE_VERSION }}"}
        job["steps"] = values
        checker.check_toolchain(job, {"env": {"PUBLISH_NODE_VERSION": "24"}})
        for value in ["${{ env.OTHER_VERSION }}", "${{ matrix.node }}", "20"]:
            with self.subTest(value=value):
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "Node>=24",
                    checker.check_toolchain,
                    job,
                    {"env": {"PUBLISH_NODE_VERSION": value}},
                )
        job["env"] = {"PUBLISH_NODE_VERSION": "26.1.0"}
        checker.check_toolchain(job, {"env": {"PUBLISH_NODE_VERSION": "20"}})

    def test_known_pack_and_publish_dry_runs_validate_the_real_script(self) -> None:
        path = self.fixture.write()
        manifest = self.fixture.root / "package.json"
        for body in [
            "npm pack --dry-run",
            "npm publish --dry-run",
            "npm publish --dry-run --ignore-scripts",
        ]:
            with self.subTest(body=body):
                manifest.write_text(
                    json.dumps(
                        {"name": "@signalsafe/example", "scripts": {"publish:dry-run": body}}
                    )
                )
                job = self.fixture.job(name="checks")
                job["steps"] = checker.steps(job) + [{"run": "npm run publish:dry-run"}]
                self.fixture.replace_job(job, name="checks")
                # Write only the workflow so the deliberately selected script is retained.
                (self.fixture.root / ".github/workflows/ci.yml").write_text(
                    dump_workflow(self.fixture.workflows["ci.yml"])
                )
                self.assertEqual(
                    checker.verify(self.fixture.root, path, REPOSITORY)["status"], "passed"
                )
        invalid_bodies: list[object] = ["npm publish", ["npm pack --dry-run"]]
        for invalid_body in invalid_bodies:
            with self.subTest(body=invalid_body):
                manifest.write_text(
                    json.dumps(
                        {
                            "name": "@signalsafe/example",
                            "scripts": {"publish:dry-run": invalid_body},
                        }
                    )
                )
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "script body",
                    checker.verify,
                    self.fixture.root,
                    path,
                    REPOSITORY,
                )
        self.assertRaisesRegex(
            checker.PolicyError,
            "unverified",
            checker.classify,
            {"steps": [{"run": "npm run publish:dry-run"}]},
        )
        self.assertIsNone(
            checker.classify(
                {
                    "defaults": {"run": {"working-directory": "typescript"}},
                    "steps": [{"run": "npm run publish:dry-run"}],
                },
                {},
                {"typescript"},
            )
        )
        self.assertIsNone(checker.classify({"steps": [{"run": ".venv/bin/twine check dist/*"}]}))
        self.assertRaisesRegex(
            checker.PolicyError,
            "unsupported",
            checker.classify,
            {"steps": [{"run": "npm run publish:dry-run --prefix other"}]},
            {},
            {"."},
        )

    def test_manifest_publish_config_registry_and_credentials(self) -> None:
        path = self.fixture.write()
        manifest = self.fixture.root / "package.json"
        for config in [
            {"registry": "https://packages.example.invalid"},
            {"registry": ["https://registry.npmjs.org"]},
            {"_authToken": "secret"},
            {"access": "restricted"},
            {"tag": "bad tag"},
            {"provenance": "true"},
        ]:
            with self.subTest(config=config):
                manifest.write_text(
                    json.dumps({"name": "@signalsafe/example", "publishConfig": config})
                )
                self.assertRaises(
                    checker.PolicyError, checker.verify, self.fixture.root, path, REPOSITORY
                )
        for registry in ["https://registry.npmjs.org", "https://registry.npmjs.org/"]:
            with self.subTest(registry=registry):
                manifest.write_text(
                    json.dumps(
                        {
                            "name": "@signalsafe/example",
                            "publishConfig": {
                                "registry": registry,
                                "access": "public",
                                "tag": "next",
                                "provenance": True,
                            },
                        }
                    )
                )
                self.assertEqual(
                    checker.verify(self.fixture.root, path, REPOSITORY)["status"], "passed"
                )

    def test_checkout_npmrc_is_bounded_and_canonical(self) -> None:
        path = self.fixture.write()
        config = self.fixture.root / ".npmrc"
        config.write_text(
            "# reviewed registry\n\n; comment\nregistry=https://registry.npmjs.org/\n@signalsafe:registry=https://registry.npmjs.org # canonical\n"
        )
        self.assertEqual(checker.verify(self.fixture.root, path, REPOSITORY)["status"], "passed")
        for body in [
            "registry=https://packages.example.invalid",
            "//registry.npmjs.org/:_authToken=secret",
            "registry",
            "registry=${REGISTRY}",
        ]:
            with self.subTest(body=body):
                config.write_text(body)
                self.assertRaises(
                    checker.PolicyError, checker.verify, self.fixture.root, path, REPOSITORY
                )
        config.write_text(" " * (checker.MAX_DOCUMENT_BYTES + 1))
        self.assertRaisesRegex(
            checker.PolicyError, "MiB", checker.verify, self.fixture.root, path, REPOSITORY
        )
        config.unlink()
        config.symlink_to(self.fixture.root / "package.json")
        self.assertRaises(OSError, checker.verify, self.fixture.root, path, REPOSITORY)
        with patch(
            "verify_publishing.subprocess.run", side_effect=subprocess.CalledProcessError(1, "git")
        ):
            self.assertRaisesRegex(
                checker.PolicyError, "cannot enumerate", checker.check_npmrc, self.fixture.root
            )

    def test_undeclared_oidc_helpers_and_named_credentials_are_forbidden(self) -> None:
        self.fixture.replace_job(
            {
                "runs-on": "ubuntu-latest",
                "permissions": {"contents": "read", "id-token": "write"},
                "steps": [{"run": "node scripts/helper.js"}],
            },
            name="helper",
        )
        self.assert_invalid("OIDC jobs differ")
        self.fixture.replace_job({"steps": [{"run": "node scripts/helper.js"}]}, name="helper")
        self.fixture.workflows["audit.yml"] = {
            "on": {"push": {}},
            "env": {"TWINE_PASSWORD": "${{ secrets.PUBLISH_CREDENTIAL }}"},
            "jobs": {"audit": {"steps": [{"run": "echo audit"}]}},
        }
        self.assert_invalid("named npm/PyPI credential")
        del self.fixture.workflows["audit.yml"]
        (self.fixture.root / ".github/workflows/audit.yml").unlink()
        self.fixture.workflows["ci.yml"]["env"] = {"DATABASE_PASSWORD": "test-only"}
        self.assertEqual(self.fixture.verify()["status"], "passed")
        self.fixture.replace_job(
            {"permissions": "write-all", "steps": [{"run": "echo helper"}]}, name="helper"
        )
        self.assert_invalid("write-all")
        self.fixture.replace_job(
            {
                "uses": "other/remote/.github/workflows/reusable.yml@main",
                "permissions": {"contents": "read", "id-token": "write"},
            },
            name="helper",
        )
        self.assert_invalid("inspected local workflow")

    def test_reviewed_nonpublishing_oidc_exceptions_must_be_exact(self) -> None:
        self.fixture.workflows["audit.yml"] = {
            "on": {"workflow_dispatch": {}},
            "permissions": {"contents": "read"},
            "jobs": {
                "scan": {
                    "permissions": {"contents": "read", "id-token": "write"},
                    "steps": [{"run": "echo audit"}],
                }
            },
        }
        self.fixture.replace_rules(nonPublishingOidcJobs={"audit.yml": ["scan"]})
        self.assertEqual(self.fixture.verify()["status"], "passed")
        self.fixture.replace_rules(nonPublishingOidcJobs={"audit.yml": ["absent"]})
        self.assert_invalid("OIDC jobs differ")
        self.fixture.replace_rules(nonPublishingOidcJobs={"ci.yml": ["publish"]})
        self.assert_invalid("cannot include publishers")
        self.fixture.replace_rules(nonPublishingOidcJobs={"ci.yml": ["helper"]})
        self.assert_invalid("registered publishing workflow")

    def test_yaml_base_scalars_and_nested_duplicate_rejection(self) -> None:
        self.fixture.write()
        workflow = self.fixture.root / ".github/workflows/ci.yml"
        workflow.write_text("on: push\nvalues: [true, false, null, 42, 1.0, on]\n")
        loaded = checker.read_workflows(self.fixture.root)["ci.yml"]
        self.assertEqual(
            loaded, {"on": "push", "values": ["true", "false", "null", "42", "1.0", "on"]}
        )
        workflow.write_text(
            "on: push\njobs:\n  checks:\n    permissions: read\n    permissions: write\n"
        )
        self.assertRaisesRegex(
            checker.PolicyError,
            "duplicate YAML mapping key",
            checker.read_workflows,
            self.fixture.root,
        )
        # A failed document must not contaminate the parser for the next read.
        workflow.write_text("on: push\njobs: {}\n")
        self.assertEqual(checker.read_workflows(self.fixture.root)["ci.yml"]["on"], "push")

    def test_malformed_yaml_returns_a_failed_cli_result(self) -> None:
        self.fixture.write()
        (self.fixture.root / ".github/workflows/ci.yml").write_text("on: [push\njobs: {}\n")
        error = io.StringIO()
        with chdir(self.fixture.root):
            result = checker.main(
                [
                    "--root",
                    ".",
                    "--policy",
                    ".github/publishing-policy.json",
                    "--repository",
                    REPOSITORY,
                ],
                out=io.StringIO(),
                err=error,
            )
        self.assertEqual(result, 1)
        self.assertIn("Publishing source policy failed", error.getvalue())

    def test_npmrc_enumeration_uses_fixed_arguments_and_checkout_cwd(self) -> None:
        output = subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
        with patch("verify_publishing.subprocess.run", return_value=output) as run:
            checker.check_npmrc(self.fixture.root)
        run.assert_called_once_with(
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
            cwd=self.fixture.root,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )

    def test_wrapper_exemptions_apply_per_path_token(self) -> None:
        self.assertFalse(checker.has_publishing_wrapper(SOURCE + " && " + INVENTORY))
        for script in [
            "scripts/publish.sh",
            "scripts/publish_tools.mjs",
            "scripts/publish.js",
            "tools/publishing/helpers/run.py",
        ]:
            with self.subTest(script=script):
                command = SOURCE + " && node " + script
                self.assertTrue(checker.has_publishing_wrapper(command))
                self.assertRaisesRegex(
                    checker.PolicyError,
                    "publishing wrapper",
                    checker.classify,
                    {"steps": [{"run": command}]},
                )
        self.assertFalse(checker.has_publishing_wrapper("node scripts/Publish.py"))
        self.assertFalse(
            checker.has_publishing_wrapper("cat README.publish.md scripts/publish.pyc")
        )

    def test_named_credential_class_preserves_case_insensitive_names(self) -> None:
        for name in ["TWINE_PASSWORD", "twine_password", "TwInE_Client_CERT", "NPM_TOKEN"]:
            with self.subTest(name=name):
                self.assertIsNotNone(checker.NAMED_CREDENTIAL.fullmatch(name))
        self.assertIsNone(checker.NAMED_CREDENTIAL.search("DATABASE_PASSWORD"))
        self.assertIsNone(checker.NAMED_CREDENTIAL.fullmatch("TWINE_123"))

    def test_all_verification_steps_and_toolchain_replacements_are_checked(self) -> None:
        self.assertRaisesRegex(
            checker.PolicyError,
            "exact checkout paths",
            checker.invocation,
            {"steps": [{"run": SOURCE}, {"run": SOURCE.replace("--root .", "--root other")}]},
            "verify_publishing.py",
            {"--root", "--policy", "--repository"},
            set(),
            REPOSITORY,
        )
        original = checker.steps(npm_job())
        replaced = [
            original[0],
            original[1],
            {"run": "npm install --global npm@11.5.0"},
            original[2],
        ]
        self.assertRaisesRegex(
            checker.PolicyError,
            "pinned OIDC-capable npm",
            checker.check_toolchain,
            {"steps": replaced},
        )

    def test_npm_global_install_flag_requires_an_exact_token(self) -> None:
        original = self.fixture.job()
        baseline = checker.steps(original)
        for flag in ["--global=false", "--global-something"]:
            with self.subTest(flag=flag):
                command = f"npm install {flag} npm@11.21.2 --ignore-scripts"
                self.assertIsNone(checker.supported_npm_install(command))
                self.fixture.replace_job(
                    {**original, "steps": [baseline[0], {"run": command}, baseline[2]]}
                )
                self.assert_invalid("pinned OIDC-capable npm")
                # Unrelated installs cannot replace or erase an already verified global upgrade.
                self.fixture.replace_job(
                    {**original, "steps": [baseline[0], baseline[1], {"run": command}, baseline[2]]}
                )
                self.assertEqual(self.fixture.verify()["status"], "passed")

    def test_cli_passes_only_trusted_cwd_and_the_fixed_policy(self) -> None:
        with (
            chdir(self.fixture.root),
            patch.object(checker, "verify", return_value={"status": "passed"}) as verify,
        ):
            trusted_cwd = Path.cwd()
            result = checker.main(
                [
                    "--root",
                    ".",
                    "--policy",
                    ".github/publishing-policy.json",
                    "--repository",
                    REPOSITORY,
                ],
                out=io.StringIO(),
                err=io.StringIO(),
            )
        self.assertEqual(result, 0)
        verify.assert_called_once_with(
            trusted_cwd, Path(".github/publishing-policy.json"), REPOSITORY
        )
        self.assertTrue(trusted_cwd.is_absolute())
        self.assertIs(verify.call_args.args[1], checker.POLICY_FILE)

    def test_cli_rejects_external_and_symlink_roots_before_io(self) -> None:
        link = self.fixture.root / "checkout-link"
        link.symlink_to(self.fixture.root, target_is_directory=True)
        for root in [
            "..",
            "../external",
            str(self.fixture.root),
            str(self.fixture.root / "external"),
            str(link),
            "checkout-link",
        ]:
            with (
                self.subTest(root=root),
                patch.object(checker, "verify") as verify,
                patch(
                    "verify_publishing.Path.cwd",
                    side_effect=AssertionError(
                        "Rejected roots must not reach filesystem operations"
                    ),
                ),
            ):
                error = io.StringIO()
                result = checker.main(
                    [
                        "--root",
                        root,
                        "--policy",
                        ".github/publishing-policy.json",
                        "--repository",
                        REPOSITORY,
                    ],
                    out=io.StringIO(),
                    err=error,
                )
                self.assertEqual(result, 1)
                self.assertIn("Run from the repository root", error.getvalue())
                verify.assert_not_called()

    def test_cli_rejects_nonfixed_policy_paths_before_io(self) -> None:
        policy = self.fixture.write()
        (policy.parent / "policy-link.json").symlink_to(policy)
        for candidate in [
            str(policy),
            "../publishing-policy.json",
            "/outside/policy.json",
            ".github/other.json",
            ".github/policy-link.json",
        ]:
            with (
                self.subTest(policy=candidate),
                patch.object(checker, "verify") as verify,
                patch(
                    "verify_publishing.Path.cwd",
                    side_effect=AssertionError(
                        "Rejected policy paths must not reach filesystem operations"
                    ),
                ),
            ):
                error = io.StringIO()
                result = checker.main(
                    ["--root", ".", "--policy", candidate, "--repository", REPOSITORY],
                    out=io.StringIO(),
                    err=error,
                )
                self.assertEqual(result, 1)
                self.assertIn("--policy .github/publishing-policy.json", error.getvalue())
                verify.assert_not_called()

    def test_boolean_gate_dominance(self) -> None:
        predicate = "needs.policy.result == 'success'"
        for expression in [
            predicate,
            "${{ " + predicate + " }}",
            "(" + predicate + ")",
            "!cancelled() && (" + predicate + ") && (tag || manual)",
            "(" + predicate + " && x) || (" + predicate + " && y)",
            'needs["policy"].result == "success"',
        ]:
            with self.subTest(expression=expression):
                self.assertTrue(checker.mandatory_success(expression, "policy"))
        for expression in [
            "",
            "always()",
            predicate + " || manual",
            "!(" + predicate + ")",
            "needs.policy.result != 'failure'",
            "'quoted && literal' == 'x'",
            "x && y",
        ]:
            with self.subTest(expression=expression):
                self.assertFalse(checker.mandatory_success(expression, "policy"))


if __name__ == "__main__":
    unittest.main()
