"""Regression tests for complete, fresh and exactly scoped publisher snapshots."""

from __future__ import annotations

import copy
import io
import json
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import verify_publishers as verifier

REPOSITORY = "SignalSafeSoftware/tree-spec"
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def publisher(registry: str = "pypi") -> dict[str, object]:
    return {
        "registry": registry,
        "package": "signalsafe-tree-spec"
        if registry == "pypi"
        else "@signalsafe/tree-spec",
        "owner": "SignalSafeSoftware",
        "repository": "tree-spec",
        "workflow": "ci.yml",
        "environment": "pypi" if registry == "pypi" else None,
        "permissions": ["upload"]
        if registry == "pypi"
        else ["createPackage", "createStagedPackage"],
    }


def observation(binding: dict[str, object]) -> dict[str, object]:
    result = copy.deepcopy(binding)
    package = str(binding["package"])
    url = (
        f"https://www.npmjs.com/package/{package}/access"
        if binding["registry"] == "npm"
        else f"https://pypi.org/manage/project/{package}/settings/publishing/"
    )
    result["evidence"] = (
        f"{url}\nProject {package}\nTrusted Publisher\nSignalSafeSoftware/tree-spec\nci.yml\npypi"
    )
    return result


def inventory(rows: list[dict[str, object]], now: datetime = NOW) -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "repository": REPOSITORY,
        "observedAt": now.isoformat(),
        "source": verifier.SOURCE,
        "observer": "maintainer-reviewed browser observation",
        "complete": True,
        "publishers": [observation(binding) for binding in rows],
    }


class InventoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.expected = [publisher(), publisher("npm")]
        self.observed = inventory(self.expected)

    def verify(self, observed: dict[str, object] | None = None) -> None:
        verifier.validate_inventory(
            self.expected,
            self.observed if observed is None else observed,
            NOW,
            REPOSITORY,
        )

    def test_exact_two_registry_inventory_and_optional_ids(self) -> None:
        self.verify()
        rows = [observation(binding) for binding in self.expected]
        for row in rows:
            row["id"] = "same-id-in-different-packages"
        self.observed["publishers"] = rows
        self.verify()
        # Action order carries no authorization meaning.
        npm = observation(publisher("npm"))
        npm["permissions"] = ["createStagedPackage", "createPackage"]
        self.observed["publishers"] = [observation(publisher()), npm]
        self.verify()

    def test_exact_freshness_and_future_boundaries(self) -> None:
        for offset in (-verifier.MAX_AGE, verifier.FUTURE_TOLERANCE):
            with self.subTest(offset=offset):
                self.observed["observedAt"] = (NOW + offset).isoformat()
                self.verify()
        self.observed["observedAt"] = NOW.isoformat().replace("+00:00", "Z")
        self.verify()

    def test_stale_and_future_are_rejected(self) -> None:
        for offset, error in (
            (-verifier.MAX_AGE - timedelta(microseconds=1), "older than seven"),
            (verifier.FUTURE_TOLERANCE + timedelta(microseconds=1), "future"),
        ):
            self.observed["observedAt"] = (NOW + offset).isoformat()
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, error):
                self.verify()

    def test_configuration_only_skips_age_but_not_future(self) -> None:
        self.observed["observedAt"] = (NOW - timedelta(days=100)).isoformat()
        verifier.validate_inventory(
            self.expected, self.observed, NOW, REPOSITORY, require_fresh=False
        )
        self.observed["observedAt"] = (NOW + timedelta(minutes=6)).isoformat()
        with self.assertRaisesRegex(ValueError, "future"):
            verifier.validate_inventory(
                self.expected, self.observed, NOW, REPOSITORY, require_fresh=False
            )

    def test_malformed_dates_and_naive_clock(self) -> None:
        for value in (
            None,
            "",
            "2026-12-14",
            "2026-12-14T12:00:00",
            "2026-12-14T13:00:00+01:00",
            "2026-02-30T12:00:00Z",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.observed["observedAt"] = value
                self.verify()
        self.observed["observedAt"] = NOW.isoformat()
        naive_clock = NOW.replace(tzinfo=None)
        with self.assertRaisesRegex(ValueError, "clock"):
            verifier.validate_inventory(
                self.expected, self.observed, naive_clock, REPOSITORY
            )

    def test_inventory_schema_and_provenance_fail_closed(self) -> None:
        for key, value in (
            ("schemaVersion", True),
            ("schemaVersion", 2),
            ("repository", "SignalSafeSoftware/other"),
            ("source", "last-release-provenance"),
            ("complete", False),
            ("complete", "true"),
            ("observer", ""),
            ("unknown", True),
        ):
            changed = copy.deepcopy(self.observed)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.verify(changed)
        changed = copy.deepcopy(self.observed)
        del changed["complete"]
        with self.assertRaisesRegex(ValueError, "fields"):
            self.verify(changed)

    def test_repository_identity_and_scope(self) -> None:
        for repository in (
            "tree-spec",
            "SignalSafeSoftware/a/b",
            "*/tree-spec",
            "Other/tree-spec",
            "SignalSafeSoftware/RuleAtlas-ui",
            "SignalSafeSoftware/tree-spec-learner-react",
            "SignalSafeSoftware/TREE-SPEC-LEARNER-REACT",
            "SignalSafeSoftware/tree*spec",
        ):
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                verifier.validate_inventory(
                    self.expected, self.observed, NOW, repository
                )

    def test_missing_extra_duplicate_and_old_repository_rows(self) -> None:
        missing = inventory([publisher()])
        with self.assertRaisesRegex(ValueError, "exactly match"):
            self.verify(missing)
        extra = observation(publisher())
        extra["workflow"] = "old.yml"
        extra["evidence"] = str(extra["evidence"]) + "\nold.yml"
        for field, value, error in (
            ("workflow", "old.yml", "exactly match"),
            ("repository", "tree-spec-python", "differs"),
        ):
            changed = copy.deepcopy(extra)
            changed[field] = value
            rows = [observation(binding) for binding in self.expected]
            rows.append(changed)
            self.observed["publishers"] = rows
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, error):
                self.verify()
        self.observed["publishers"] = [
            observation(publisher()),
            observation(publisher()),
        ]
        with self.assertRaisesRegex(ValueError, "Duplicate trusted publisher binding"):
            self.verify()

    def test_duplicate_id_on_different_bindings(self) -> None:
        first = observation(publisher())
        second = copy.deepcopy(first)
        second["workflow"] = "other.yml"
        second["evidence"] = str(second["evidence"]) + "\nother.yml"
        first["id"] = second["id"] = "same-id"
        self.observed["publishers"] = [first, second]
        with self.assertRaisesRegex(ValueError, "Duplicate trusted publisher id"):
            self.verify()

    def test_invalid_binding_records(self) -> None:
        for field, value in (
            ("registry", "gitlab"),
            ("package", "../secret"),
            ("owner", "Other"),
            ("repository", "tree-spec-python"),
            ("workflow", "*.yml"),
            ("workflow", ".github/workflows/ci.yml"),
            ("environment", "(Any)"),
            ("environment", "any"),
            ("environment", "none"),
            ("environment", "null"),
            ("environment", "*"),
            ("environment", None),
            ("environment", "production"),
            ("permissions", []),
            ("permissions", "upload"),
            ("permissions", [None]),
            ("permissions", ["admin"]),
            ("permissions", ["upload", "upload"]),
            ("id", ""),
            ("unknown", True),
        ):
            row = observation(publisher())
            row[field] = value
            self.observed["publishers"] = [row]
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.verify()
        row = observation(publisher())
        del row["permissions"]
        self.observed["publishers"] = [row]
        with self.assertRaisesRegex(ValueError, "fields"):
            self.verify()

    def test_inventory_container_bounds_and_nonobjects(self) -> None:
        cases: tuple[object, ...] = (
            None,
            [],
            "publishers",
            [None],
            [{}],
            [publisher()] * (verifier.MAX_PUBLISHERS + 1),
        )
        for rows in cases:
            with self.subTest(rows=type(rows).__name__), self.assertRaises(ValueError):
                self.observed["publishers"] = rows
                self.verify()
        with self.assertRaisesRegex(ValueError, "string keys"):
            verifier.record({1: "untrusted"}, "record")

    def test_evidence_requires_complete_page_identity_and_visible_text(self) -> None:
        for value in (
            None,
            "x" * (verifier.MAX_EVIDENCE_LENGTH + 1),
            "",
            "https://evil.test/\ncontent",
            "https://pypi.org/manage/project/signalsafe-tree-spec/settings/publishing/",
            "https://pypi.org/manage/project/signalsafe-tree-spec/settings/publishing/\n   ",
            "https://pypi.org/manage/project/signalsafe-tree-spec/settings/publishing/\nProject only",
        ):
            row = observation(publisher())
            row["evidence"] = value
            self.observed["publishers"] = [row]
            with (
                self.subTest(value_type=type(value).__name__),
                self.assertRaises(ValueError),
            ):
                self.verify()

    def test_text_bounds_and_control_characters(self) -> None:
        for value in (
            None,
            "",
            " ",
            "x" * 256,
            " trailing ",
            "new\nline",
            "null\x00byte",
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "Invalid"),
            ):
                verifier.text(value, "value")

    def test_npm_named_environment_and_permission_changes(self) -> None:
        binding = publisher("npm")
        binding["environment"] = "npm"
        binding["permissions"] = ["manageDistTags"]
        row = observation(binding)
        row["evidence"] = str(row["evidence"]) + "\nnpm"
        valid = inventory([binding])
        valid["publishers"] = [row]
        verifier.validate_inventory([binding], valid, NOW, REPOSITORY)
        # An added permission is a policy mismatch even when supported by the registry.
        row["permissions"] = ["manageDistTags", "createPackage"]
        snapshot = inventory([binding])
        snapshot["publishers"] = [row]
        with self.assertRaisesRegex(ValueError, "exactly match"):
            verifier.validate_inventory([binding], snapshot, NOW, REPOSITORY)


class CommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.expected = [publisher()]
        self.policy: dict[str, object] = {
            "schemaVersion": 1,
            "repository": REPOSITORY,
            "publishers": self.expected,
            "workflowPolicy": {"ownedBySourceVerifier": True},
        }
        self.snapshot = inventory(self.expected, datetime.now(UTC))
        self.policy_path = self.root / "policy.json"
        self.inventory_path = self.root / "inventory.json"
        self.write_inputs()
        self.arguments = [
            "--policy",
            str(self.policy_path),
            "--inventory",
            str(self.inventory_path),
            "--repository",
            REPOSITORY,
        ]

    def write_inputs(self) -> None:
        self.policy_path.write_text(json.dumps(self.policy), encoding="utf-8")
        self.inventory_path.write_text(json.dumps(self.snapshot), encoding="utf-8")

    def command(self, extra: list[str] | None = None) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = verifier.main(self.arguments + ([] if extra is None else extra))
        return result, stdout.getvalue(), stderr.getvalue()

    def test_success_and_configuration_only_labels(self) -> None:
        status, stdout, stderr = self.command()
        self.assertEqual((status, stderr), (0, ""))
        self.assertIn("Fresh reviewed registry snapshot", stdout)
        self.assertIn("no live registry read", stdout)
        self.snapshot["observedAt"] = (
            datetime.now(UTC) - timedelta(days=8)
        ).isoformat()
        self.write_inputs()
        self.assertEqual(self.command()[0], 1)
        status, stdout, stderr = self.command(["--configuration-only"])
        self.assertEqual((status, stderr), (0, ""))
        self.assertIn("freshness not checked", stdout)
        del self.policy["workflowPolicy"]
        self.write_inputs()
        self.assertEqual(self.command(["--configuration-only"])[0], 0)

    def test_bad_policy_documents(self) -> None:
        for key, value in (
            ("schemaVersion", 3),
            ("repository", "SignalSafeSoftware/other"),
            ("publishers", {}),
            ("publishers", [None]),
            ("unknown", "value"),
        ):
            original = copy.deepcopy(self.policy)
            self.policy[key] = value
            self.write_inputs()
            with self.subTest(key=key, value=value):
                status, stdout, stderr = self.command()
                self.assertEqual((status, stdout), (1, ""))
                self.assertIn("verification failed", stderr)
            self.policy = original

    def test_missing_file_invalid_json_and_nonobject(self) -> None:
        self.inventory_path.unlink()
        self.assertEqual(self.command()[0], 1)
        for value in (
            "{",
            "[]",
            '{"duplicate":1,"duplicate":2}',
            '{"unsupported":NaN}',
            '{"unsupported":Infinity}',
            '{"unsupported":-Infinity}',
        ):
            self.inventory_path.write_text(value, encoding="utf-8")
            with self.subTest(value=value):
                self.assertEqual(self.command()[0], 1)

    def test_size_limit_applies_before_json_parse_including_multibyte(self) -> None:
        for contents in (
            " " * (verifier.MAX_JSON_BYTES + 1),
            '"' + "é" * (verifier.MAX_JSON_BYTES // 2) + '"',
        ):
            self.inventory_path.write_text(contents, encoding="utf-8")
            with self.subTest(multibyte="é" in contents):
                status, _, stderr = self.command()
                self.assertEqual(status, 1)
                self.assertIn("one MiB", stderr)

    def test_symlink_external_path_and_nonregular_are_refused(self) -> None:
        original = self.root / "original.json"
        self.inventory_path.rename(original)
        self.inventory_path.symlink_to(original)
        self.assertEqual(self.command()[0], 1)
        self.inventory_path.unlink()
        self.inventory_path.mkdir()
        self.assertEqual(self.command()[0], 1)
        with self.assertRaises(ValueError):
            verifier.load_json("/outside-checkout/publishers.json")

    def test_direct_cli_entry_point(self) -> None:
        script = str(Path(verifier.__file__))
        with (
            patch.object(sys, "argv", [script, *self.arguments]),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            runpy.run_path(script, run_name="__main__")
        self.assertEqual(error.exception.code, 0)
