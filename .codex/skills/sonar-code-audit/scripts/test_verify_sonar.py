"""Exercise completion decisions against incomplete and contradictory evidence."""

from __future__ import annotations

import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import verify_sonar as verifier


def complete() -> dict[str, str]:
    values = {}
    for prefix in ("", "new_"):
        values.update(
            {
                prefix + "lines_to_cover": "12",
                prefix + "uncovered_lines": "0",
                prefix + "conditions_to_cover": "6",
                prefix + "uncovered_conditions": "0",
                prefix + "coverage": "100.0",
                prefix + "security_hotspots": "0",
                prefix + "sca_count_any_issue": "0",
                prefix + "security_hotspots_to_review_status": "0",
            }
        )
    return values


def dependency_page(records=None, index=1, total=None):
    records = [] if records is None else records
    return {
        "issuesReleases": records,
        "page": {
            "pageIndex": index,
            "pageSize": 500,
            "total": len(records) if total is None else total,
        },
    }


class DependencyInventory(unittest.TestCase):
    def test_every_active_status_fails_even_with_zero_summary_counts(self):
        self.assertEqual(verifier.dependency_failures([]), [])
        self.assertEqual(
            verifier.dependency_failures([{"status": "FIXED"}, {"status": "SAFE"}]), []
        )
        for status in ("OPEN", "CONFIRM", "ACCEPT"):
            self.assertTrue(verifier.dependency_failures([{"status": status}]))
        for status in (None, "NEW_UNKNOWN_STATUS", []):
            with self.assertRaises(verifier.VerificationError):
                verifier.dependency_failures([{"status": status}])

    def test_vendor_sca_destination_and_credentials_are_fixed(self):
        client = verifier.Client("unit-sca-reader")
        with patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b"{}")) as opening:
            client.read(verifier.SCA_ENDPOINT, {"projectKey": "example"})
        request = opening.call_args.args[0]
        self.assertEqual(
            request.full_url, "https://api.sonarcloud.io/sca/issues-releases?projectKey=example"
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer unit-sca-reader")

    def test_all_statuses_and_pages_are_read_without_severity_or_scope_filters(self):
        client = verifier.Client("unit-sca-reader")
        first = {"key": "risk-1", "status": "ACCEPT"}
        second = {"key": "risk-2", "status": "SAFE"}
        with patch.object(
            client,
            "read",
            side_effect=[
                dependency_page([first], total=2),
                dependency_page([second], index=2, total=2),
            ],
        ) as reading:
            risks = client.pages(
                verifier.SCA_ENDPOINT,
                "issuesReleases",
                {"projectKey": "example", "branchKey": "main"},
            )
        self.assertEqual(risks, [first, second])
        self.assertEqual(
            reading.call_args.args[1],
            {"projectKey": "example", "branchKey": "main", "pageIndex": "2", "pageSize": "500"},
        )
        for metadata in (
            None,
            {},
            {"pageIndex": 2, "pageSize": 500},
            {"pageIndex": 1, "pageSize": 100},
            {"pageIndex": True, "pageSize": 500},
            {"pageIndex": 1.0, "pageSize": 500},
            {"pageIndex": 1, "pageSize": 500.0},
        ):
            with (
                patch.object(client, "read", return_value={"page": metadata}),
                self.assertRaises(verifier.VerificationError),
            ):
                client.pages(verifier.SCA_ENDPOINT, "issuesReleases", {})


class Decisions(unittest.TestCase):
    def test_complete_evidence_passes(self):
        self.assertEqual(verifier.policy_failures(complete(), [], []), [])

    def test_rounded_badge_cannot_hide_uncovered_lines_or_conditions(self):
        for metric in (
            "uncovered_lines",
            "uncovered_conditions",
            "new_uncovered_lines",
            "new_uncovered_conditions",
        ):
            with self.subTest(metric=metric):
                values = complete()
                values[metric] = "1"
                self.assertTrue(verifier.policy_failures(values, [], []))

    def test_missing_coverage_or_risk_inventory_is_unknown(self):
        for metric in (
            "lines_to_cover",
            "uncovered_lines",
            "conditions_to_cover",
            "uncovered_conditions",
            "new_lines_to_cover",
            "coverage",
            "sca_count_any_issue",
            "new_sca_count_any_issue",
            "security_hotspots",
        ):
            with self.subTest(metric=metric):
                values = complete()
                del values[metric]
                with self.assertRaises(verifier.VerificationError):
                    verifier.policy_failures(values, [], [])

    def test_zero_new_lines_is_not_applicable(self):
        values = complete()
        for key in ("lines_to_cover", "uncovered_lines"):
            values["new_" + key] = "0"
        for key in ("new_coverage", "new_conditions_to_cover", "new_uncovered_conditions"):
            del values[key]
        self.assertEqual(verifier.policy_failures(values, [], []), [])

    def test_any_active_or_accepted_code_issue_fails(self):
        for status in ("OPEN", "CONFIRMED", "ACCEPTED"):
            with self.subTest(status=status):
                self.assertTrue(
                    verifier.policy_failures(
                        complete(), [{"key": "one", "issueStatus": status}], []
                    )
                )

    def test_each_dependency_scope_and_hotspot_review_are_enforced(self):
        for key in ("sca_count_any_issue", "new_sca_count_any_issue"):
            values = complete()
            values[key] = "1"
            self.assertTrue(verifier.policy_failures(values, [], []))
        for prefix in ("", "new_"):
            values = complete()
            values[prefix + "security_hotspots"] = "1"
            with self.assertRaises(verifier.VerificationError):
                verifier.policy_failures(values, [], [])
            values[prefix + "security_hotspots_reviewed"] = "99.9"
            self.assertTrue(verifier.policy_failures(values, [], []))
            values[prefix + "security_hotspots_reviewed"] = "100"
            self.assertEqual(verifier.policy_failures(values, [], []), [])

    def test_only_explicit_gate_sca_values_can_replace_missing_measures(self):
        values = complete()
        del values["sca_count_any_issue"]
        condition = {"metricKey": "sca_count_any_issue", "actualValue": "0"}
        self.assertEqual(verifier.policy_failures(values, [], [condition]), [])
        with self.assertRaises(verifier.VerificationError):
            verifier.policy_failures(
                values, [], [{"metricKey": "sca_count_any_issue", "status": "OK"}]
            )

    def test_invalid_numeric_counters_fail(self):
        for value in ("NaN", "Infinity", "-1", "garbage", False, None):
            with self.subTest(value=value), self.assertRaises(verifier.VerificationError):
                verifier.number(value, "example")
        for value in ("0.5", "99"):
            values = complete()
            values["uncovered_lines"] = value
            with self.assertRaises(verifier.VerificationError):
                verifier.policy_failures(values, [], [])

    def test_modern_and_period_measure_shapes(self):
        rows = [
            {"metric": "coverage", "value": "100"},
            {"metric": "new_coverage", "period": {"value": "100"}},
            {"metric": "new_lines_to_cover", "periods": [{"index": 1, "value": "12"}]},
        ]
        self.assertEqual(
            verifier.measures_by_key({"component": {"measures": rows}}),
            {"coverage": "100", "new_coverage": "100", "new_lines_to_cover": "12"},
        )
        with self.assertRaises(verifier.VerificationError):
            verifier.measures_by_key({"component": {"measures": rows + rows}})

    def test_scanner_report_identity_and_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report-task.txt"
            path.write_text(
                "\nserverUrl=https://sonarcloud.io\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example&pullRequest=42\n",
                encoding="utf-8",
            )
            self.assertEqual(
                verifier.report_task(path, "example", {"pullRequest": "42"}, root=Path(directory))[
                    "ceTaskId"
                ],
                "task-1",
            )
            for project, scope in [
                ("wrong", {"pullRequest": "42"}),
                ("example", {"pullRequest": "43"}),
                ("example", {"branch": "main"}),
            ]:
                with self.assertRaises(verifier.VerificationError):
                    verifier.report_task(path, project, scope, root=Path(directory))

    def test_paginated_inventory_does_not_ignore_second_page(self):
        client = verifier.Client("test-only-token")
        pages = [
            {"issues": [{"key": "a"}], "paging": {"total": 2}},
            {"issues": [{"key": "b", "issueStatus": "ACCEPTED"}], "paging": {"total": 2}},
        ]
        with patch.object(client, "read", side_effect=pages):
            self.assertEqual(
                [r["key"] for r in client.pages("issues/search", "issues", {})], ["a", "b"]
            )

    def test_incomplete_unstable_or_duplicate_pages_fail(self):
        for pages in (
            [{"issues": [], "paging": {"total": 1}}],
            [{"issues": [], "paging": {}}],
            [
                {"issues": [{"key": "a"}], "paging": {"total": 2}},
                {"issues": [{"key": "a"}], "paging": {"total": 2}},
            ],
            [
                {"issues": [{"key": "a"}], "paging": {"total": 2}},
                {"issues": [{"key": "b"}], "paging": {"total": 3}},
            ],
        ):
            client = verifier.Client("test-only-token")
            with (
                self.subTest(pages=pages),
                patch.object(client, "read", side_effect=pages),
                self.assertRaises(verifier.VerificationError),
            ):
                client.pages("issues/search", "issues", {})


class EvidenceValidation(unittest.TestCase):
    def test_measure_shapes_reject_invalid_objects_and_ignore_unavailable_values(self):
        for data in (
            {},
            {"component": []},
            {"component": {"measures": None}},
            {"component": {"measures": [None]}},
            {"component": {"measures": [{"metric": 3}]}},
        ):
            with self.subTest(data=data), self.assertRaises(verifier.VerificationError):
                verifier.measures_by_key(data)
        self.assertEqual(
            verifier.measures_by_key(
                {
                    "component": {
                        "measures": [
                            {"metric": "missing"},
                            {"metric": "malformed", "periods": [{}, {}]},
                            {"metric": "number", "value": 100},
                            {"metric": "null-period", "period": {}},
                        ]
                    }
                }
            ),
            {},
        )

    def test_coverage_denominators_and_exact_review_counts(self):
        values = complete()
        values["new_lines_to_cover"] = values["new_uncovered_lines"] = "0"
        del values["new_conditions_to_cover"]
        values["new_uncovered_conditions"] = "1"
        with self.assertRaisesRegex(verifier.VerificationError, "lack their denominator"):
            verifier.policy_failures(values, [], [])
        for prefix in ("", "new_"):
            for key, value in (("coverage", "99.9"), ("security_hotspots", "1.5")):
                values = complete()
                values[prefix + key] = value
                if key == "coverage":
                    self.assertIn(
                        prefix + "coverage is below 100", verifier.policy_failures(values, [], [])
                    )
                else:
                    with self.assertRaisesRegex(verifier.VerificationError, "hotspot count"):
                        verifier.policy_failures(values, [], [])
            values = complete()
            values.update(
                {
                    prefix + "security_hotspots": "20001",
                    prefix + "security_hotspots_reviewed": "100",
                    prefix + "security_hotspots_to_review_status": "1",
                }
            )
            self.assertTrue(
                verifier.policy_failures(values, [], []),
                "A rounded 100% cannot hide an outstanding hotspot",
            )
        values = complete()
        del values["sca_count_any_issue"]
        with self.assertRaises(verifier.VerificationError):
            verifier.policy_failures(
                values, [], [{"metricKey": "sca_count_any_issue", "actualValue": "0"}] * 2
            )

    def test_client_uses_only_the_configured_destination_and_parses_objects(self):
        client = verifier.Client("unit-test-only-credential")
        with patch(
            "urllib.request.OpenerDirector.open", return_value=io.BytesIO(b'{"valid":true}')
        ) as opening:
            self.assertEqual(client.read("issues/search", {"project": "a/b"}), {"valid": True})
        request = opening.call_args.args[0]
        self.assertEqual(request.full_url, "https://sonarcloud.io/api/issues/search?project=a%2Fb")
        self.assertEqual(request.get_header("Authorization"), "Bearer unit-test-only-credential")
        self.assertEqual(opening.call_args.kwargs["timeout"], 30)
        with (
            patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b"[]")),
            self.assertRaisesRegex(verifier.VerificationError, "expected an object"),
        ):
            client.read("issues/search", {})

    def test_authenticated_transport_rejects_same_host_and_cross_host_redirects(self):
        client = verifier.Client("unit-test-only-credential")
        handlers = [
            handler
            for handler in client.transport.handlers
            if isinstance(handler, verifier.urllib.request.HTTPRedirectHandler)
        ]
        self.assertEqual(len(handlers), 1)
        self.assertIsInstance(handlers[0], verifier.RejectRedirects)
        for destination in (verifier.HOST + "/elsewhere", "https://example.invalid/"):
            request = verifier.urllib.request.Request(verifier.HOST + "/api/known")
            with (
                self.subTest(destination=destination),
                self.assertRaises(urllib.error.HTTPError) as caught,
            ):
                handlers[0].redirect_request(
                    request,
                    io.BytesIO(b"unread redirect body"),
                    302,
                    "Found",
                    verifier.HTTPMessage(),
                    destination,
                )
            self.assertEqual(caught.exception.code, 302)
            caught.exception.close()

    def test_network_failures_and_response_bodies_cannot_disclose_credentials(self):
        client = verifier.Client("unit-test-only-credential")
        failures = [
            urllib.error.HTTPError(
                "https://sonarcloud.io/api/a",
                403,
                "unit-test-only-credential",
                {},
                io.BytesIO(b"private server body"),
            ),
            urllib.error.URLError("unit-test-only-credential"),
            TimeoutError("unit-test-only-credential"),
            ValueError("Invalid header value: unit-test-only-credential"),
        ]
        for failure in failures:
            with (
                self.subTest(kind=type(failure).__name__),
                patch("urllib.request.OpenerDirector.open", side_effect=failure),
            ):
                with self.assertRaises(verifier.VerificationError) as caught:
                    client.read("issues/search", {})
                self.assertNotIn("unit-test-only-credential", str(caught.exception))
                self.assertNotIn("private server body", str(caught.exception))
        with (
            patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b"not JSON")),
            self.assertRaisesRegex(verifier.VerificationError, "unavailable or invalid"),
        ):
            client.read("issues/search", {})

    def test_inventory_validation_and_bounded_pagination(self):
        invalid = [
            {"issues": None, "paging": {"total": 0}},
            {"issues": [None], "paging": {"total": 1}},
            {"issues": [], "paging": {"total": -1}},
            {"issues": [], "paging": {"total": True}},
            {"issues": [{}], "paging": {"total": 1}},
            {"issues": [{"key": 1}], "paging": {"total": 1}},
            {"issues": [{"key": "a"}], "paging": {"total": 0}},
        ]
        client = verifier.Client("unit-test")
        for response in invalid:
            with (
                self.subTest(response=response),
                patch.object(client, "read", return_value=response),
                self.assertRaises(verifier.VerificationError),
            ):
                client.pages("issues/search", "issues", {})
        with patch.object(client, "read", return_value={"issues": [], "total": 0}):
            self.assertEqual(client.pages("issues/search", "issues", {}), [])
        responses = [
            {"issues": [{"key": str(page)}], "paging": {"total": 101}} for page in range(100)
        ]
        with (
            patch.object(client, "read", side_effect=responses),
            self.assertRaisesRegex(verifier.VerificationError, "exceeds supported pagination"),
        ):
            client.pages("issues/search", "issues", {})


class RepositoryFixture(unittest.TestCase):
    def setUp(self):
        public_lookup = patch.object(verifier, "public_reader", return_value=None)
        public_lookup.start()
        self.addCleanup(public_lookup.stop)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.policy = self.root / "sonar-coverage.json"
        self.write("src/main.ts", "export const value = 1;\n")
        self.write("scripts/helper.py", "value = 1\n")
        self.write(".codex/skills/sonar-code-audit/scripts/verify_sonar.py", "value = 1\n")
        self.write(".codex/other/helpers.py", "unrelated_skill = 1\n")
        self.write("src/contracts.d.ts", "declare const value: number;\n")
        self.write("tests/main.test.ts", 'test("owned test", () => {});\n')
        self.write("README.md", "Fixture repository\n")
        self.write(
            "coverage/lcov.info",
            "TN:owning suite\nSF:src/main.ts\nDA:1,1\nBRDA:1,0,0,1\nFNDA:1,work\nend_of_record\n",
        )
        self.write("coverage/shared.xml", self.xml())
        self.write(
            "sonar-project.properties",
            "# executable ownership\nsonar.sources=src,scripts,.codex/skills/sonar-code-audit/scripts\nsonar.tests=tests\nsonar.test.inclusions=tests/**\nsonar.python.coverage.reportPaths=coverage/shared.xml\n",
        )
        self.write_policy({"reports": ["coverage/lcov.info", "coverage/shared.xml"]})
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True, capture_output=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "-c",
                "user.name=Test Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "local fixture",
            ],
            check=True,
            capture_output=True,
        )
        self.revision = subprocess.check_output(
            ["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True
        ).strip()

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_policy(self, policy):
        self.policy.write_text(json.dumps(policy), encoding="utf-8")

    def xml(
        self,
        filename="scripts/helper.py",
        line='<line number="1" hits="1" branch="true" condition-coverage="100% (2/2)"/>',
    ):
        return (
            '<coverage><sources><source>.</source><source/></sources><packages><package><classes><class filename="'
            + filename
            + '"><lines>'
            + line
            + '</lines></class><class filename=".codex/skills/sonar-code-audit/scripts/verify_sonar.py"><lines><line number="1" hits="1"/></lines></class></classes></package></packages></coverage>'
        )


class NativeReports(RepositoryFixture):
    def test_relative_absolute_and_outside_paths(self):
        self.assertEqual(verifier.repository_path(self.root, "src/main.ts"), "src/main.ts")
        self.assertEqual(
            verifier.repository_path(self.root, str(self.root / "src/main.ts")), "src/main.ts"
        )
        with self.assertRaisesRegex(verifier.VerificationError, "outside the checkout"):
            verifier.repository_path(self.root, "../outside.ts")

    def test_lcov_counts_are_real_and_every_native_gap_fails(self):
        path = self.root / "coverage/lcov.info"
        self.assertEqual(verifier.lcov_files(path, self.root), {"src/main.ts": 3})
        for counter in ("DA:1,0", "FNDA:0,work", "BRDA:1,0,0,0", "BRDA:1,0,0,-"):
            path.write_text("SF:src/main.ts\n" + counter + "\n", encoding="utf-8")
            with (
                self.subTest(counter=counter),
                self.assertRaisesRegex(verifier.VerificationError, "uncovered"),
            ):
                verifier.lcov_files(path, self.root)
        path.write_text("DA:1,1\n", encoding="utf-8")
        with self.assertRaisesRegex(verifier.VerificationError, "precede the source identity"):
            verifier.lcov_files(path, self.root)
        path.write_text("TN:no source\n", encoding="utf-8")
        with self.assertRaisesRegex(verifier.VerificationError, "no source records"):
            verifier.lcov_files(path, self.root)
        path.write_text("SF:src/main.ts\nLF:0\n", encoding="utf-8")
        self.assertEqual(verifier.lcov_files(path, self.root), {"src/main.ts": 0})

    def test_cobertura_paths_branches_and_missing_data(self):
        path = self.root / "coverage/shared.xml"
        self.assertEqual(
            verifier.cobertura_files(path, self.root),
            {"scripts/helper.py": 1, ".codex/skills/sonar-code-audit/scripts/verify_sonar.py": 1},
        )
        for xml, diagnostic in [
            ("<coverage><class/></coverage>", "no filename"),
            (self.xml("missing.py"), "absent or ambiguous"),
            (self.xml(line='<line hits="0"/>'), "uncovered lines"),
            (
                self.xml(line='<line hits="1" branch="true" condition-coverage="50% (1/2)"/>'),
                "unknown conditions",
            ),
            (self.xml(line='<line hits="1" branch="true"/>'), "unknown conditions"),
            ("<coverage/>", "no source records"),
        ]:
            path.write_text(xml, encoding="utf-8")
            with (
                self.subTest(diagnostic=diagnostic),
                self.assertRaisesRegex(verifier.VerificationError, diagnostic),
            ):
                verifier.cobertura_files(path, self.root)
        self.write("helper.py", "another = 1\n")
        path.write_text(
            self.xml("helper.py").replace("<source>.</source>", "<source>scripts</source>"),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(verifier.VerificationError, "absent or ambiguous"):
            verifier.cobertura_files(path, self.root)
        path.write_text(self.xml(line=""), encoding="utf-8")
        self.assertEqual(verifier.cobertura_files(path, self.root)["scripts/helper.py"], 0)

    def test_test_and_declaration_classification(self):
        for name in (
            "tests/unit.ts",
            "__tests__/case.js",
            "test/unit.py",
            "test_case.py",
            "case_test.py",
            "types.d.ts",
            "types.d.mts",
            "types.d.cts",
            "entry.test.ts",
            "entry.spec.js",
        ):
            with self.subTest(name=name):
                self.assertTrue(verifier.is_test_or_declaration(name))
        self.assertFalse(verifier.is_test_or_declaration("src/entry.ts"))

    def test_complete_inventory_covers_nested_languages_and_shared_verifier(self):
        result = verifier.coverage_inventory(self.root, self.policy)
        self.assertEqual(
            result["eligibleFiles"],
            [
                ".codex/skills/sonar-code-audit/scripts/verify_sonar.py",
                "scripts/helper.py",
                "src/main.ts",
            ],
        )
        self.assertIn("src/main.ts", result["reportedFiles"])

    def test_coverage_policy_requires_real_reports_and_substantive_exact_exceptions(self):
        for policy in (
            [],
            {},
            {"reports": []},
            {"reports": "file"},
            {"reports": [1]},
            {"reports": ["coverage/lcov.info"], "nonExecutable": []},
            {"reports": ["coverage/lcov.info"], "nonExecutable": {"src/main.ts": 1}},
            {"reports": ["coverage/lcov.info"], "nonExecutable": {"src/main.ts": "short"}},
            {
                "reports": ["coverage/lcov.info"],
                "nonExecutable": {
                    "missing.ts": "No authored executable statements in type declarations."
                },
            },
        ):
            self.write_policy(policy)
            with self.subTest(policy=policy), self.assertRaises(verifier.VerificationError):
                verifier.coverage_inventory(self.root, self.policy)

    def test_uncovered_eligible_files_and_executable_empty_records_are_rejected(self):
        self.write_policy({"reports": ["coverage/lcov.info"]})
        with self.assertRaisesRegex(verifier.VerificationError, "absent from native coverage"):
            verifier.coverage_inventory(self.root, self.policy)
        self.write_policy({"reports": ["coverage/lcov.info", "coverage/shared.xml"]})
        self.write("coverage/lcov.info", "SF:src/main.ts\nLF:0\n")
        with self.assertRaisesRegex(
            verifier.VerificationError, "empty|no executable|zero|No executable"
        ):
            verifier.coverage_inventory(self.root, self.policy)

    def test_exact_non_executable_exception_does_not_erase_other_files(self):
        self.write("src/types.ts", "export type Value = string;\n")
        subprocess.run(
            ["git", "-C", str(self.root), "add", "src/types.ts"], check=True, capture_output=True
        )
        self.write_policy(
            {
                "reports": ["coverage/lcov.info", "coverage/shared.xml"],
                "nonExecutable": {
                    "src/types.ts": "Type-only declarations; no authored executable statements."
                },
            }
        )
        result = verifier.coverage_inventory(self.root, self.policy)
        self.assertNotIn("src/types.ts", result["eligibleFiles"])
        self.assertIn("src/main.ts", result["eligibleFiles"])

    def test_test_harnesses_need_exact_reasons_and_matching_sonar_test_ownership(self):
        reason = "Assertion-only installed consumer smoke test; not product implementation."
        for harnesses in ([], {"src/main.ts": 1}, {"src/main.ts": "short"}):
            self.write_policy(
                {
                    "reports": ["coverage/lcov.info", "coverage/shared.xml"],
                    "testHarnesses": harnesses,
                }
            )
            with (
                self.subTest(harnesses=harnesses),
                self.assertRaisesRegex(verifier.VerificationError, "Test harnesses require"),
            ):
                verifier.coverage_inventory(self.root, self.policy)
        self.write_policy(
            {
                "reports": ["coverage/lcov.info", "coverage/shared.xml"],
                "testHarnesses": {"src/main.ts": reason},
                "nonExecutable": {
                    "src/main.ts": "Type-only declarations; no executable statements."
                },
            }
        )
        with self.assertRaisesRegex(verifier.VerificationError, "stale or non-executable"):
            verifier.coverage_inventory(self.root, self.policy)
        self.write("smoke.mjs", "assert.equal(actual, expected);\n")
        subprocess.run(
            ["git", "-C", str(self.root), "add", "smoke.mjs"], check=True, capture_output=True
        )
        self.write_policy(
            {
                "reports": ["coverage/lcov.info", "coverage/shared.xml"],
                "testHarnesses": {"smoke.mjs": reason},
            }
        )
        with self.assertRaisesRegex(verifier.VerificationError, "not classified as a Sonar test"):
            verifier.coverage_inventory(self.root, self.policy)
        original = (self.root / "sonar-project.properties").read_text(encoding="utf-8")
        self.write(
            "sonar-project.properties",
            original + "sonar.tests=tests,smoke.mjs\nsonar.test.inclusions=tests/**,smoke.mjs\n",
        )
        self.assertNotIn(
            "smoke.mjs", verifier.coverage_inventory(self.root, self.policy)["eligibleFiles"]
        )
        self.write(
            "sonar-project.properties",
            original + "sonar.tests=.\nsonar.test.inclusions=tests/**,smoke.mjs\n",
        )
        self.assertEqual(
            verifier.coverage_inventory(self.root, self.policy)["testHarnesses"],
            {"smoke.mjs": reason},
        )

    def test_repository_root_source_scope_and_restricted_test_roots_preserve_product_helpers(self):
        for properties in (
            "sonar.sources=.\nsonar.tests=tests\n",
            "sonar.sources=.\nsonar.tests=scripts\nsonar.test.inclusions=scripts/*.test.mjs\n",
            "sonar.sources=.\nsonar.tests=scripts\nsonar.test.exclusions=scripts/helper.py\n",
        ):
            self.write("sonar-project.properties", properties)
            with self.subTest(properties=properties):
                self.assertIn(
                    "scripts/helper.py",
                    verifier.coverage_inventory(self.root, self.policy)["eligibleFiles"],
                )

    def test_test_exclusion_cannot_be_claimed_as_a_completed_test_harness(self):
        self.write("smoke.mjs", "assert.equal(actual, expected);\n")
        subprocess.run(
            ["git", "-C", str(self.root), "add", "smoke.mjs"], check=True, capture_output=True
        )
        self.write_policy(
            {
                "reports": ["coverage/lcov.info", "coverage/shared.xml"],
                "testHarnesses": {
                    "smoke.mjs": "Assertion-only installed consumer smoke test; not product implementation."
                },
            }
        )
        for properties in (
            "sonar.sources=.\nsonar.tests=.\nsonar.test.inclusions=smoke.mjs\nsonar.test.exclusions=smoke.mjs\n",
            "sonar.sources=.\nsonar.tests=.\nsonar.test.inclusions=other.mjs\n",
            "sonar.sources=.\nsonar.tests=tests\nsonar.test.inclusions=smoke.mjs\n",
        ):
            self.write("sonar-project.properties", properties)
            with (
                self.subTest(properties=properties),
                self.assertRaisesRegex(
                    verifier.VerificationError, "not classified as a Sonar test"
                ),
            ):
                verifier.coverage_inventory(self.root, self.policy)

    def test_native_coverage_cannot_hide_sonar_omission_test_reclassification_or_exclusion(self):
        variants = [
            "sonar.sources=src\n",
            "sonar.sources=src,scripts,.codex/skills/sonar-code-audit/scripts\nsonar.exclusions=src/**\n",
            "sonar.sources=src,scripts,.codex/skills/sonar-code-audit/scripts\nsonar.coverage.exclusions=scripts/**\n",
            "sonar.sources=src,scripts,.codex/skills/sonar-code-audit/scripts\nsonar.test.inclusions=src/**\n",
            "sonar.sources=src,scripts,.codex/skills/sonar-code-audit/scripts\nsonar.tests=scripts\n",
        ]
        for properties in variants:
            self.write("sonar-project.properties", properties)
            with (
                self.subTest(properties=properties),
                self.assertRaisesRegex(verifier.VerificationError, "omitted from Sonar"),
            ):
                verifier.coverage_inventory(self.root, self.policy)


class ProviderReports(unittest.TestCase):
    revision = "a" * 40

    def metadata(self, pr=False):
        return {
            "key" if pr else "name": "42" if pr else "main",
            "isMain": not pr,
            "commit": {"sha": self.revision},
            "analysisDate": "2026-12-13T00:00:00+0000",
        }

    def responses(self, pr=False):
        row = self.metadata(pr)
        return [
            {"pullRequests" if pr else "branches": [row]},
            {"task": {"status": "SUCCESS", "componentKey": "example", "analysisId": "analysis-1"}},
            {"projectStatus": {"status": "OK", "conditions": []}},
            {"issues": [], "paging": {"total": 0}},
            {
                "component": {
                    "measures": [
                        {"metric": key, "value": value} for key, value in complete().items()
                    ]
                }
            },
            dependency_page(),
            {"pullRequests" if pr else "branches": [dict(row)]},
        ]

    def test_exact_branch_and_pr_analysis_inventory(self):
        for scope in ({"branch": "main"}, {"pullRequest": "42"}):
            client = verifier.Client("unit-test")
            with (
                self.subTest(scope=scope),
                patch.object(client, "read", side_effect=self.responses("pullRequest" in scope)),
            ):
                result = verifier.collect(client, "example", scope, "task-1", self.revision, "main")
            self.assertEqual(result["analysisId"], "analysis-1")
            self.assertEqual(result["failures"], [])
            self.assertEqual(result["revisionEvidence"]["commit"]["sha"], self.revision)

    def test_accepted_risk_cannot_pass_zero_numeric_metrics(self):
        rows = self.responses()
        rows[-2] = dependency_page([{"key": "accepted-risk", "status": "ACCEPT"}])
        client = verifier.Client("unit-test")
        with patch.object(client, "read", side_effect=rows):
            result = verifier.collect(
                client, "example", {"branch": "main"}, "task-1", self.revision
            )
        self.assertEqual(result["dependencyRisks"][0]["key"], "accepted-risk")
        self.assertEqual(result["failures"], ["1 Open/Confirmed/Accepted dependency risks"])

    def test_provider_metadata_requires_exact_unique_revision_and_timestamp(self):
        for rows in (
            None,
            [],
            [None],
            [self.metadata(), self.metadata()],
            [{**self.metadata(), "commit": None}],
            [{**self.metadata(), "commit": {"sha": "b" * 40}}],
            [{**self.metadata(), "analysisDate": None}],
            [{**self.metadata(), "analysisDate": ""}],
        ):
            client = verifier.Client("unit-test")
            with (
                self.subTest(rows=rows),
                patch.object(client, "read", return_value={"branches": rows}),
                self.assertRaises(verifier.VerificationError),
            ):
                verifier.revision_evidence(client, "example", {"branch": "main"}, self.revision)

    def test_collect_rejects_wrong_default_task_analysis_and_gate(self):
        variants = []
        rows = self.responses()
        rows[0]["branches"][0]["isMain"] = False
        variants.append(rows)
        for task in (
            None,
            {"status": "PENDING"},
            {"status": "SUCCESS", "componentKey": "wrong"},
            {"status": "SUCCESS", "componentKey": "example"},
            {"status": "SUCCESS", "componentKey": "example", "analysisId": ""},
        ):
            rows = self.responses()
            rows[1] = {"task": task}
            variants.append(rows)
        for gate in (None, {}, {"conditions": None}):
            rows = self.responses()
            rows[2] = {"projectStatus": gate}
            variants.append(rows)
        for rows in variants:
            client = verifier.Client("unit-test")
            with (
                self.subTest(rows=rows),
                patch.object(client, "read", side_effect=rows),
                self.assertRaises(verifier.VerificationError),
            ):
                verifier.collect(
                    client, "example", {"branch": "main"}, "task-1", self.revision, "main"
                )

    def test_failed_gate_and_changed_scope_never_pass(self):
        rows = self.responses()
        rows[2]["projectStatus"]["status"] = "ERROR"
        client = verifier.Client("unit-test")
        with patch.object(client, "read", side_effect=rows):
            self.assertIn(
                "Exact-analysis quality gate is not OK",
                verifier.collect(client, "example", {"branch": "main"}, "task-1", self.revision)[
                    "failures"
                ],
            )
        rows = self.responses()
        rows[-1]["branches"][0]["analysisDate"] = "2026-12-14T00:00:00+0000"
        with (
            patch.object(client, "read", side_effect=rows),
            self.assertRaisesRegex(verifier.VerificationError, "scope changed"),
        ):
            verifier.collect(client, "example", {"branch": "main"}, "task-1", self.revision)

    def test_report_scope_including_implicit_main_is_explicitly_authorized(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report-task.txt"
            good = "serverUrl=https://sonarcloud.io/\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example\n"
            path.write_text(good, encoding="utf-8")
            self.assertEqual(
                verifier.report_task(
                    path, "example", {"branch": "main"}, "main", root=Path(directory)
                )["ceTaskId"],
                "task-1",
            )
            for content in (
                good.replace("task-1", "invalid task!"),
                good.replace("https://sonarcloud.io/dashboard", "http://sonarcloud.io/dashboard"),
                good.replace("https://sonarcloud.io/dashboard", "https://other.invalid/dashboard"),
                good.replace("?id=example", "?id=wrong"),
                good.replace("?id=example", "?id=example&pullRequest=42"),
            ):
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(verifier.VerificationError):
                    verifier.report_task(
                        path, "example", {"branch": "main"}, "main", root=Path(directory)
                    )
            path.write_text(
                good.replace("?id=example", "?id=example&branch=feature"), encoding="utf-8"
            )
            self.assertEqual(
                verifier.report_task(
                    path, "example", {"branch": "feature"}, "main", root=Path(directory)
                )["ceTaskId"],
                "task-1",
            )


class CompleteOverallCoverage(RepositoryFixture):
    def setUp(self):
        super().setUp()
        self.provider = ProviderReports()
        self.provider.revision = self.revision
        self.inventory = verifier.coverage_inventory(self.root, self.policy)

    def responses(self, pr=True):
        rows = self.provider.responses(pr)
        values = {
            key: value for key, value in complete().items() if key not in verifier.NEW_COVERAGE
        }
        values.update({"lines_to_cover": "13676", "conditions_to_cover": "5235"})
        rows[4]["component"]["measures"] = [
            {"metric": key, "value": value} for key, value in values.items()
        ]
        return rows

    def collect(self, rows, pr=True, inventory=True):
        client = verifier.Client("unit-test")
        with patch.object(client, "read", side_effect=rows):
            return verifier.collect(
                client,
                "example",
                {"pullRequest": "42"} if pr else {"branch": "main"},
                "task-1",
                self.revision,
                "main",
                native_inventory=self.inventory if inventory else None,
            )

    def test_complete_overall_pr_evidence_preserves_raw_unknowns(self):
        rows = self.responses()
        raw = dict(verifier.measures_by_key(rows[4]))
        result = self.collect(rows)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["measures"], raw)
        self.assertTrue(set(verifier.NEW_COVERAGE).isdisjoint(result["measures"]))
        self.assertEqual(result["analysisId"], "analysis-1")
        self.assertEqual(result["revisionEvidence"]["commit"]["sha"], self.revision)
        self.assertEqual(
            result["newCodeCoverageEvidence"],
            {
                "state": "covered-by-complete-overall-evidence",
                "basis": "complete-overall-coverage",
                "rawNewCoverageMetrics": "absent",
                "rawNewDenominators": "unknown",
                "rawNewCoveragePercentage": "unknown",
                "nativeEligibleFileCount": len(self.inventory["eligibleFiles"]),
            },
        )
        rows = self.responses()
        for item in rows[4]["component"]["measures"]:
            if item["metric"] == "conditions_to_cover":
                item["value"] = "0"
        self.assertEqual(self.collect(rows)["failures"], [])
        numeric = self.collect(self.provider.responses(True))
        self.assertEqual(numeric["failures"], [])
        self.assertNotIn("newCodeCoverageEvidence", numeric)

    def test_duplicate_raw_overall_measures_fail_regardless_of_value_order(self):
        for key in (*verifier.COVERAGE, "coverage"):
            for invalid in (None, 100, "invalid"):
                for first in (True, False):
                    rows = self.responses()
                    records = rows[4]["component"]["measures"]
                    duplicate = {"metric": key, "value": invalid}
                    records.insert(0 if first else len(records), duplicate)
                    with (
                        self.subTest(key=key, invalid=invalid, first=first),
                        self.assertRaisesRegex(verifier.VerificationError, "Duplicate measure"),
                    ):
                        self.collect(rows)
        with self.assertRaisesRegex(verifier.VerificationError, "Duplicate measure"):
            verifier.measures_by_key(
                {"component": {"measures": [{"metric": "unavailable"}, {"metric": "unavailable"}]}}
            )

    def test_every_partial_new_coverage_response_stays_on_strict_numeric_path(self):
        for mask in range(1, 1 << len(verifier.NEW_COVERAGE)):
            rows = self.responses()
            for index, key in enumerate(verifier.NEW_COVERAGE):
                if mask & (1 << index):
                    rows[4]["component"]["measures"].append(
                        {"metric": key, "value": complete()[key]}
                    )
            if mask == (1 << len(verifier.NEW_COVERAGE)) - 1:
                self.assertEqual(self.collect(rows)["failures"], [])
            else:
                with self.subTest(mask=mask), self.assertRaises(verifier.VerificationError):
                    self.collect(rows)

    def test_present_invalid_new_records_cannot_be_discarded_as_absent(self):
        for key in verifier.NEW_COVERAGE:
            for fields in (
                {},
                {"value": None},
                {"value": 0},
                {"period": {}},
                {"periods": [{}, {}]},
                {"value": ""},
                {"value": "invalid"},
            ):
                rows = self.responses()
                rows[4]["component"]["measures"].append({"metric": key, **fields})
                with (
                    self.subTest(key=key, fields=fields),
                    self.assertRaises(verifier.VerificationError),
                ):
                    self.collect(rows)

    def test_branch_and_absent_or_invalid_native_inventory_never_supply_proof(self):
        rows = self.responses(False)
        with self.assertRaises(verifier.VerificationError):
            self.collect(rows, pr=False)
        rows = self.responses()
        with self.assertRaises(verifier.VerificationError):
            self.collect(rows, inventory=False)
        values = verifier.measures_by_key(self.responses()[4])
        for inventory in (
            {},
            {"eligibleFiles": "source.py"},
            {"eligibleFiles": []},
            {"eligibleFiles": [None]},
            {"eligibleFiles": [""]},
            {"eligibleFiles": ["source.py", "source.py"]},
            {"eligibleFiles": ["source.py"]},
            {"eligibleFiles": ["source.py"], "reportedFiles": "source.py"},
            {"eligibleFiles": ["source.py"], "reportedFiles": []},
        ):
            with self.subTest(inventory=inventory), self.assertRaises(verifier.VerificationError):
                verifier.policy_failures(
                    values, [], [], scope={"pullRequest": "42"}, native_inventory=inventory
                )

    def test_missing_bad_or_rounded_overall_evidence_never_qualifies(self):
        for key in (*verifier.COVERAGE, "coverage"):
            for value in (None, "invalid", "NaN", "-1"):
                rows = self.responses()
                records = rows[4]["component"]["measures"]
                rows[4]["component"]["measures"] = [
                    item for item in records if item["metric"] != key
                ]
                if value is not None:
                    rows[4]["component"]["measures"].append({"metric": key, "value": value})
                with (
                    self.subTest(key=key, value=value),
                    self.assertRaises(verifier.VerificationError),
                ):
                    self.collect(rows)
        for key, value in (
            ("uncovered_lines", "1"),
            ("uncovered_conditions", "1"),
            ("lines_to_cover", "0"),
            ("coverage", "99.99"),
        ):
            rows = self.responses()
            for item in rows[4]["component"]["measures"]:
                if item["metric"] == key:
                    item["value"] = value
            with self.subTest(key=key), self.assertRaises(verifier.VerificationError):
                self.collect(rows)

    def test_alternate_proof_keeps_all_finding_and_gate_failures(self):
        variants = []
        rows = self.responses()
        rows[3] = {
            "issues": [{"key": "accepted-code", "status": "ACCEPTED"}],
            "paging": {"total": 1},
        }
        variants.append(rows)
        for key in (
            "sca_count_any_issue",
            "new_sca_count_any_issue",
            "security_hotspots",
            "new_security_hotspots",
        ):
            rows = self.responses()
            records = rows[4]["component"]["measures"]
            for item in records:
                if item["metric"] == key:
                    item["value"] = "1"
            if key.endswith("security_hotspots"):
                records.append({"metric": key + "_reviewed", "value": "0"})
            variants.append(rows)
        for status in ("OPEN", "CONFIRM", "ACCEPT"):
            rows = self.responses()
            rows[-2] = dependency_page([{"key": "risk", "status": status}])
            variants.append(rows)
        rows = self.responses()
        rows[2]["projectStatus"]["status"] = "ERROR"
        variants.append(rows)
        for rows in variants:
            with self.subTest(rows=rows):
                self.assertTrue(self.collect(rows)["failures"])

    def test_alternate_proof_still_rejects_stale_identity_and_task(self):
        for position in (0, -1):
            rows = self.responses()
            rows[position]["pullRequests"][0]["commit"] = {"sha": "b" * 40}
            with self.subTest(position=position), self.assertRaises(verifier.VerificationError):
                self.collect(rows)
        rows = self.responses()
        rows[-1]["pullRequests"][0]["analysisDate"] = "changed"
        with self.assertRaisesRegex(verifier.VerificationError, "scope changed"):
            self.collect(rows)
        rows = self.responses()
        rows[1]["task"]["componentKey"] = "wrong-project"
        with self.assertRaises(verifier.VerificationError):
            self.collect(rows)

    def test_main_passes_only_its_current_validated_inventory(self):
        self.write(
            ".scannerwork/report-task.txt",
            "serverUrl=https://sonarcloud.io\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example&pullRequest=42\n",
        )
        client = verifier.Client("unit-test")
        arguments = [
            "verify_sonar.py",
            "--project",
            "example",
            "--pull-request",
            "42",
            "--revision",
            self.revision,
            "--default-branch",
            "main",
            "--output",
            "overall.json",
        ]
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            with (
                patch.object(sys, "argv", arguments),
                patch.object(verifier, "credential_clients", return_value=(client, client)),
                patch.object(client, "read", side_effect=self.responses()) as reading,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(verifier.main(), 0)
                result = json.loads((self.root / "overall.json").read_text())
                self.assertEqual(result["coverageInventory"], self.inventory)
                self.assertEqual(
                    result["newCodeCoverageEvidence"]["basis"], "complete-overall-coverage"
                )
                self.write("coverage/lcov.info", "SF:src/main.ts\nDA:1,0\nend_of_record\n")
                reading.reset_mock()
                self.assertEqual(verifier.main(), 1)
                reading.assert_not_called()
                result = json.loads((self.root / "overall.json").read_text())
                self.assertEqual(result["state"], "unknown-or-invalid")
                self.assertNotIn("newCodeCoverageEvidence", result)
        finally:
            os.chdir(previous)


class CommandLine(RepositoryFixture):
    def call(self, arguments=None, token=True, failures=None, main_function=None):
        argv = [
            "verify_sonar.py",
            "--project",
            "example",
            "--branch",
            "main",
            "--revision",
            self.revision,
            "--default-branch",
            "main",
            "--output",
            "result.json",
        ]
        if arguments:
            argv.extend(arguments)
        self.write(
            ".scannerwork/report-task.txt",
            "serverUrl=https://sonarcloud.io\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example\n",
        )
        result = {
            "project": "example",
            "revision": self.revision,
            "failures": [] if failures is None else failures,
        }
        environment = dict(os.environ)
        environment.pop("SONAR_TOKEN", None)
        if token:
            environment["SONAR_TOKEN"] = "unit-test-only-credential"
        previous = Path.cwd()
        stream = io.StringIO()
        try:
            os.chdir(self.root)
            with (
                patch.object(sys, "argv", argv),
                patch.dict(os.environ, environment, clear=True),
                patch.object(verifier, "collect", return_value=result),
                contextlib.redirect_stdout(stream),
            ):
                code = (main_function or verifier.main)()
        finally:
            os.chdir(previous)
        return (
            code,
            json.loads((self.root / "result.json").read_text(encoding="utf-8")),
            stream.getvalue(),
        )

    def test_success_failure_missing_token_and_wrong_revisions(self):
        code, data, _ = self.call()
        self.assertEqual(code, 0)
        self.assertEqual(len(data["coverageInventory"]["eligibleFiles"]), 3)
        self.assertEqual(self.call(failures=["one open risk"])[0], 1)
        for extra, token, expected in [
            (["--revision", "invalid"], True, "full Git revision"),
            (["--revision", "b" * 40], True, "differs from checkout"),
            ([], False, "SONAR_TOKEN is unavailable"),
        ]:
            code, data, printed = self.call(extra, token=token)
            self.assertEqual(code, 1)
            self.assertIn(expected, data["failures"][0])
            self.assertNotIn("unit-test-only-credential", printed)

    def test_pr_scope_and_safe_unknown_errors(self):
        arguments = [
            "verify_sonar.py",
            "--project",
            "example",
            "--pull-request",
            "42",
            "--revision",
            self.revision,
            "--default-branch",
            "main",
            "--output",
            "result.json",
        ]
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            for error in (
                OSError("unit-test-only-credential"),
                json.JSONDecodeError("unit-test-only-credential", "x", 0),
                verifier.ET.ParseError("unit-test-only-credential"),
            ):
                with (
                    patch.object(sys, "argv", arguments),
                    patch.object(verifier, "coverage_inventory", side_effect=error),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    self.assertEqual(verifier.main(), 1)
                data = json.loads((self.root / "result.json").read_text(encoding="utf-8"))
                self.assertEqual(data["failures"], [type(error).__name__])
                self.assertNotIn("unit-test-only-credential", json.dumps(data))
            self.write(
                ".scannerwork/report-task.txt",
                "serverUrl=https://sonarcloud.io\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example&pullRequest=42\n",
            )
            with (
                patch.object(sys, "argv", arguments),
                patch.dict(os.environ, {"SONAR_TOKEN": "unit-test"}),
                patch.object(verifier, "collect", return_value={"failures": []}) as collecting,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(verifier.main(), 0)
            self.assertEqual(collecting.call_args.args[2], {"pullRequest": "42"})
        finally:
            os.chdir(previous)

    def test_actual_module_entrypoint_uses_the_same_native_and_provider_evidence(self):
        self.write(
            ".scannerwork/report-task.txt",
            "serverUrl=https://sonarcloud.io\nprojectKey=example\nceTaskId=task-1\ndashboardUrl=https://sonarcloud.io/dashboard?id=example\n",
        )
        provider = ProviderReports()
        provider.revision = self.revision
        responses = [io.BytesIO(json.dumps(row).encode()) for row in [{}, *provider.responses()]]
        arguments = [
            "verify_sonar.py",
            "--project",
            "example",
            "--branch",
            "main",
            "--revision",
            self.revision,
            "--default-branch",
            "main",
            "--output",
            "entrypoint.json",
        ]
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            with (
                patch.object(sys, "argv", arguments),
                patch.dict(os.environ, {"SONAR_TOKEN": "unit-test"}),
                patch("urllib.request.OpenerDirector.open", side_effect=responses),
                contextlib.redirect_stdout(io.StringIO()),
                self.assertRaises(SystemExit) as exited,
            ):
                runpy.run_path(str(Path(verifier.__file__)), run_name="__main__")
            self.assertEqual(exited.exception.code, 0)
            self.assertEqual(
                json.loads((self.root / "entrypoint.json").read_text(encoding="utf-8"))[
                    "analysisId"
                ],
                "analysis-1",
            )
        finally:
            os.chdir(previous)


class BoundedPaths(RepositoryFixture):
    def test_directory_descriptors_close_on_success_and_every_exception_path(self):
        (self.root / "nested" / "inner").mkdir(parents=True)
        original_open = os.open
        failure = RuntimeError("body failed")

        def fail_inside_parent():
            with verifier.repository_parent(self.root, "nested/inner/report.json"):
                raise failure

        for outcome in ("success", "body-error", "traversal-error"):
            opened = []

            def tracking_open(*args, **kwargs):
                descriptor = original_open(*args, **kwargs)
                opened.append(descriptor)
                return descriptor

            with (
                self.subTest(outcome=outcome),
                patch("os.open", side_effect=tracking_open),
            ):
                if outcome == "traversal-error":
                    with (
                        self.assertRaises(FileNotFoundError),
                        verifier.repository_parent(self.root, "nested/missing/report.json"),
                    ):
                        pass
                elif outcome == "body-error":
                    with self.assertRaisesRegex(RuntimeError, "body failed"):
                        fail_inside_parent()
                else:
                    with verifier.repository_parent(self.root, "nested/inner/report.json") as (
                        fd,
                        name,
                    ):
                        self.assertEqual(name, "report.json")
                        self.assertEqual(fd, opened[-1])
            self.assertGreaterEqual(len(opened), 2)
            for descriptor in opened:
                with self.assertRaises(OSError):
                    os.fstat(descriptor)

    def test_lexical_escape_is_rejected_before_any_filesystem_lookup(self):
        with patch("os.open") as opening:
            with self.assertRaisesRegex(verifier.VerificationError, "outside the checkout"):
                verifier.read_text(self.root, "../neighbor.txt")
            opening.assert_not_called()
        with patch("os.open") as opening:
            with self.assertRaisesRegex(verifier.VerificationError, "identify a file"):
                verifier.read_text(self.root, ".")
            opening.assert_not_called()

    def test_empty_and_invalid_path_text_fails_before_filesystem_access(self):
        for value in ("", "invalid\0name"):
            with self.subTest(value=value), patch("os.open") as opening:
                with self.assertRaisesRegex(verifier.VerificationError, "nonempty filesystem path"):
                    verifier.read_text(self.root, value)
                opening.assert_not_called()

    def test_utf8_nested_output_is_created_and_replaced_only_inside_checkout(self):
        verifier.write_output(
            self.root, "reports/nested/result.json", {"label": "first longer text ✓"}
        )
        self.assertEqual(
            json.loads(verifier.read_text(self.root, "reports/nested/result.json"))["label"],
            "first longer text ✓",
        )
        verifier.write_output(self.root, "reports/nested/result.json", {"label": "short ✓"})
        self.assertEqual(
            json.loads(verifier.read_text(self.root, "reports/nested/result.json"))["label"],
            "short ✓",
        )

    def test_report_and_source_symlinks_are_not_followed_even_inside_the_checkout(self):
        original = self.write("target.txt", "original benign fixture")
        self.root.joinpath("linked.txt").symlink_to(original)
        self.root.joinpath("linked-directory").symlink_to(
            self.root / "src", target_is_directory=True
        )
        for value in ("linked.txt", "linked-directory/main.ts"):
            with self.subTest(value=value), self.assertRaises(OSError):
                verifier.read_text(self.root, value)
        with self.assertRaises(OSError):
            verifier.write_output(self.root, "linked.txt", {"label": "replacement"})
        with self.assertRaises(OSError):
            verifier.write_output(self.root, "linked-directory/main.ts", {"label": "replacement"})
        self.assertEqual(original.read_text(encoding="utf-8"), "original benign fixture")
        self.assertEqual(
            self.root.joinpath("src/main.ts").read_text(encoding="utf-8"),
            "export const value = 1;\n",
        )
        self.write("coverage/lcov.info", "SF:linked.txt\nDA:1,1\n")
        with self.assertRaises(OSError):
            verifier.lcov_files(self.root / "coverage/lcov.info", self.root)

    def test_lcov_source_presence_and_counter_shapes_are_verified(self):
        path = self.root / "coverage/lcov.info"
        path.write_text("SF:absent.ts\nDA:1,1\n", encoding="utf-8")
        with self.assertRaisesRegex(verifier.VerificationError, "source is absent"):
            verifier.lcov_files(path, self.root)
        path.write_text("SF:src/main.ts\nDA:1\n", encoding="utf-8")
        with self.assertRaisesRegex(verifier.VerificationError, "Malformed native LCOV"):
            verifier.lcov_files(path, self.root)

    def test_only_regular_files_are_read_or_replaced(self):
        from types import SimpleNamespace

        target = self.write("regular.txt", "preserved")
        with patch("os.fstat", return_value=SimpleNamespace(st_mode=verifier.stat.S_IFIFO)):
            with self.assertRaisesRegex(verifier.VerificationError, "regular checkout file"):
                verifier.read_text(self.root, "regular.txt")
            with self.assertRaisesRegex(verifier.VerificationError, "regular checkout file"):
                verifier.write_output(self.root, "regular.txt", {"label": "unexpected"})
        self.assertEqual(target.read_text(encoding="utf-8"), "preserved")

    def test_cobertura_checks_absolute_source_roots_before_lookup(self):
        path = self.root / "coverage/shared.xml"
        path.write_text(
            self.xml("helper.py").replace(
                "<source>.</source>", f"<source>{self.root}/scripts</source>"
            ),
            encoding="utf-8",
        )
        self.assertIn("scripts/helper.py", verifier.cobertura_files(path, self.root))
        path.write_text(
            self.xml("helper.py").replace(
                "<source>.</source>", "<source>/outside-checkout</source>"
            ),
            encoding="utf-8",
        )
        with patch.object(verifier, "source_exists", wraps=verifier.source_exists) as lookup:
            with self.assertRaisesRegex(verifier.VerificationError, "outside the checkout"):
                verifier.cobertura_files(path, self.root)
            self.assertEqual([call.args[1] for call in lookup.call_args_list], ["helper.py"])

    def test_owned_shell_scripts_cannot_silently_disappear_from_native_coverage(self):
        self.write("examples/mysql-tls.sh", "#!/bin/sh\nexit 0\n")
        subprocess.run(
            ["git", "-C", str(self.root), "add", "examples/mysql-tls.sh"],
            check=True,
            capture_output=True,
        )
        with self.assertRaisesRegex(verifier.VerificationError, "examples/mysql-tls.sh"):
            verifier.coverage_inventory(self.root, self.policy)
        for suffix in (".sh", ".bash", ".zsh"):
            with self.subTest(suffix=suffix):
                self.assertTrue(verifier.executable_file("examples/owned" + suffix))


class CredentialSeparation(unittest.TestCase):
    def test_analysis_credentials_remain_required_and_optional_read_credentials_are_separate(self):
        with (
            patch.dict(os.environ, {"SONAR_READ_TOKEN": "unit-read"}, clear=True),
            self.assertRaises(verifier.VerificationError),
        ):
            verifier.credential_clients("example")
        with (
            patch.dict(os.environ, {"SONAR_TOKEN": "unit-analysis"}, clear=True),
            patch.object(verifier, "public_reader", return_value=None),
        ):
            analysis, reader = verifier.credential_clients("example")
            self.assertIs(analysis, reader)
        with patch.dict(
            os.environ,
            {"SONAR_TOKEN": "unit-analysis", "SONAR_READ_TOKEN": "unit-read"},
            clear=True,
        ):
            analysis, reader = verifier.credential_clients("example")
            self.assertEqual(analysis.token, "unit-analysis")
            self.assertEqual(reader.token, "unit-read")
            self.assertIsNot(analysis, reader)

    def test_public_reads_require_exact_anonymous_project_identity(self):
        public = {"key": "example", "qualifier": "TRK", "visibility": "public"}
        invalid = [
            None,
            [],
            {},
            {**public, "key": "other"},
            {**public, "qualifier": "FIL"},
            {**public, "visibility": "private"},
        ]
        for component in invalid:
            with (
                self.subTest(component=component),
                patch.object(verifier.Client, "read", return_value={"component": component}),
            ):
                self.assertIsNone(verifier.public_reader("example"))
        with patch.object(
            verifier.Client, "read", side_effect=verifier.VerificationError("denied")
        ):
            self.assertIsNone(verifier.public_reader("example"))
        with (
            patch.dict(os.environ, {"SONAR_TOKEN": "unit-analysis"}, clear=True),
            patch.object(verifier.Client, "read", return_value={"component": public}) as reading,
        ):
            analysis, reader = verifier.credential_clients("example")
            self.assertIsNot(analysis, reader)
            self.assertEqual(analysis.token, "unit-analysis")
            self.assertIsNone(reader.token)
            reading.assert_called_once_with("components/show", {"component": "example"})

    def test_public_requests_never_send_an_authentication_header(self):
        client = verifier.Client(None)
        with patch("urllib.request.OpenerDirector.open", return_value=io.BytesIO(b"{}")) as opening:
            self.assertEqual(client.read("components/show", {"component": "example"}), {})
        self.assertIsNone(opening.call_args.args[0].get_header("Authorization"))

    def test_only_task_and_exact_gate_use_the_analysis_client(self):
        provider = ProviderReports()
        rows = provider.responses()
        analysis = verifier.Client("unit-analysis")
        reader = verifier.Client("unit-read")
        with (
            patch.object(analysis, "read", side_effect=rows[1:3]) as analyzing,
            patch.object(
                reader, "read", side_effect=[rows[0], rows[3], rows[4], rows[5], rows[6]]
            ) as reading,
        ):
            result = verifier.collect(
                analysis,
                "example",
                {"branch": "main"},
                "task-1",
                provider.revision,
                "main",
                read_client=reader,
            )
        self.assertEqual(result["failures"], [])
        self.assertEqual(
            [call.args[0] for call in analyzing.call_args_list],
            ["ce/task", "qualitygates/project_status"],
        )
        self.assertEqual(
            [call.args[0] for call in reading.call_args_list],
            [
                "project_branches/list",
                "issues/search",
                "measures/component",
                verifier.SCA_ENDPOINT,
                "project_branches/list",
            ],
        )

    def test_anonymous_public_metrics_still_require_authenticated_sca_inventory(self):
        provider = ProviderReports()
        rows = provider.responses()
        analysis = verifier.Client("unit-analysis")
        reader = verifier.Client(None)
        with (
            patch.object(analysis, "read", side_effect=[rows[1], rows[2], rows[5]]) as analyzing,
            patch.object(
                reader, "read", side_effect=[rows[0], rows[3], rows[4], rows[6]]
            ) as reading,
        ):
            result = verifier.collect(
                analysis,
                "example",
                {"branch": "main"},
                "task-1",
                provider.revision,
                read_client=reader,
            )
        self.assertEqual(result["failures"], [])
        self.assertEqual(
            analyzing.call_args.args,
            (
                verifier.SCA_ENDPOINT,
                {"projectKey": "example", "branchKey": "main", "pageSize": "500", "pageIndex": "1"},
            ),
        )
        self.assertNotIn(verifier.SCA_ENDPOINT, [call.args[0] for call in reading.call_args_list])

    def test_non_issue_inventory_does_not_receive_an_unrelated_organization_filter(self):
        client = verifier.Client("unit-read")
        with patch.object(
            client, "read", return_value={"hotspots": [], "paging": {"total": 0}}
        ) as reading:
            self.assertEqual(client.pages("hotspots/search", "hotspots", {}), [])
        self.assertNotIn("organization", reading.call_args.args[1])


class CommandPathGuards(RepositoryFixture):
    def test_every_cli_file_argument_is_checkout_bounded_without_network_queries(self):
        base = [
            "verify_sonar.py",
            "--project",
            "example",
            "--branch",
            "main",
            "--revision",
            self.revision,
            "--default-branch",
            "main",
            "--output",
            "guard-result.json",
        ]
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            for option in ("--coverage-policy", "--task-file", "--output"):
                stream = io.StringIO()
                with (
                    self.subTest(option=option),
                    patch.object(sys, "argv", base + [option, "../neighbor.txt"]),
                    patch.object(verifier, "coverage_inventory") as inventory,
                    patch.object(verifier.Client, "read") as reading,
                    contextlib.redirect_stdout(stream),
                ):
                    self.assertEqual(verifier.main(), 1)
                    self.assertIn("outside the checkout", stream.getvalue())
                    inventory.assert_not_called()
                    reading.assert_not_called()
        finally:
            os.chdir(previous)

    def test_bounded_output_failures_are_reported_without_uncontrolled_error_text(self):
        result = {"project": "example", "revision": self.revision, "failures": []}
        with patch.object(verifier, "write_output", side_effect=OSError("unit-private-value")):
            failed = verifier.save_result(self.root, Path("result.json"), result)
        self.assertEqual(failed["failures"], ["OSError"])
        self.assertNotIn("unit-private-value", json.dumps(failed))


class OutputPreservation(RepositoryFixture):
    def test_git_metadata_and_tracked_sources_cannot_be_output_destinations(self):
        original = self.root.joinpath("src/main.ts").read_text(encoding="utf-8")
        for name, message in (
            ("src/main.ts", "tracked checkout work"),
            (".git/new-result.json", "Git metadata"),
            ("nested/.git/result.json", "Git metadata"),
        ):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(verifier.VerificationError, message),
            ):
                verifier.write_output(self.root, name, {"failures": []})
        self.assertEqual(self.root.joinpath("src/main.ts").read_text(encoding="utf-8"), original)
        self.assertFalse(self.root.joinpath(".git/new-result.json").exists())
        self.assertFalse(self.root.joinpath("nested").exists())

    def test_unrelated_existing_json_and_nonjson_files_remain_unchanged(self):
        contents = [
            "Unrelated note",
            "[1, 2]",
            '{"generatedBy":"another-tool","formatVersion":1}',
            '{"generatedBy":"signalsafe-sonar-verifier","formatVersion":true}',
            '{"generatedBy":"signalsafe-sonar-verifier","formatVersion":2}',
        ]
        for index, original in enumerate(contents):
            name = f"unrelated-{index}.json"
            self.write(name, original)
            with (
                self.subTest(original=original),
                self.assertRaisesRegex(verifier.VerificationError, "not an owned generated report"),
            ):
                verifier.write_output(self.root, name, {"failures": []})
            self.assertEqual(self.root.joinpath(name).read_text(encoding="utf-8"), original)

    def test_invalid_utf8_existing_output_is_preserved_without_decoding_details(self):
        path = self.root / "unrelated-binary.json"
        original = b"\xff\x00unrelated bytes"
        path.write_bytes(original)
        with self.assertRaisesRegex(verifier.VerificationError, "not an owned generated report"):
            verifier.write_output(self.root, "unrelated-binary.json", {"failures": []})
        self.assertEqual(path.read_bytes(), original)

    def test_only_own_format_can_be_replaced_without_leaving_old_trailing_bytes(self):
        first = verifier.write_output(
            self.root, "reports/result.json", {"details": "long detail " * 20, "failures": []}
        )
        self.assertEqual(first["generatedBy"], "signalsafe-sonar-verifier")
        self.assertEqual(first["formatVersion"], 1)
        final = verifier.write_output(self.root, "reports/result.json", {"failures": ["one risk"]})
        self.assertEqual(
            json.loads(self.root.joinpath("reports/result.json").read_text(encoding="utf-8")), final
        )
        self.assertNotIn(
            "long detail", self.root.joinpath("reports/result.json").read_text(encoding="utf-8")
        )

    def test_linked_own_reports_cannot_mutate_another_path(self):
        verifier.write_output(self.root, "first.json", {"failures": []})
        original = self.root.joinpath("first.json").read_bytes()
        os.link(self.root / "first.json", self.root / "second.json")
        with self.assertRaisesRegex(verifier.VerificationError, "multiply-linked"):
            verifier.write_output(self.root, "second.json", {"failures": ["replacement"]})
        self.assertEqual(self.root.joinpath("first.json").read_bytes(), original)
        self.assertEqual(self.root.joinpath("second.json").read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
