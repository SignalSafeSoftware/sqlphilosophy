"""Fail package CI on incomplete Sonar code, dependency or coverage evidence."""

from __future__ import annotations

import argparse
import datetime
import fnmatch
import json
import os
import re
import stat
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from http.client import HTTPMessage
from pathlib import Path
from typing import IO, Any, TextIO

HOST = "https://sonarcloud.io"
SCA_ENDPOINT = "sca/issues-releases"
SCA_HOST = "https://api.sonarcloud.io"
GENERATED_BY = "signalsafe-sonar-verifier"
FORMAT_VERSION = 1
COVERAGE = ("lines_to_cover", "uncovered_lines", "conditions_to_cover", "uncovered_conditions")
NEW_COVERAGE = (*("new_" + key for key in COVERAGE), "new_coverage")
METRICS = (
    *COVERAGE,
    *NEW_COVERAGE,
    "coverage",
    "security_hotspots",
    "security_hotspots_reviewed",
    "new_security_hotspots",
    "new_security_hotspots_reviewed",
    "security_hotspots_to_review_status",
    "new_security_hotspots_to_review_status",
    "sca_count_any_issue",
    "new_sca_count_any_issue",
)
EXECUTABLE_SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".mts",
    ".cts",
    ".py",
    ".sh",
    ".bash",
    ".zsh",
}
LCOV_COUNTERS = {"DA": 1, "FNDA": 0, "BRDA": 3}


class VerificationError(ValueError):
    """Required evidence is invalid, unavailable or fails the completion policy."""


def number(value: Any, label: str) -> Decimal:
    if not isinstance(value, str):
        raise VerificationError(f"Missing numeric evidence: {label}")
    try:
        parsed = Decimal(value)
    except InvalidOperation as error:
        raise VerificationError(f"Invalid numeric evidence: {label}") from error
    if not parsed.is_finite() or parsed < 0:
        raise VerificationError(f"Invalid numeric evidence: {label}")
    return parsed


def object_records(value: Any, diagnostic: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise VerificationError(diagnostic)
    records = []
    for item in value:
        if not isinstance(item, dict):
            raise VerificationError(diagnostic)
        records.append(item)
    return records


def measure_value(item: dict[str, Any]) -> Any:
    value = item.get("value")
    if value is not None:
        return value
    period = item.get("period")
    if isinstance(period, dict):
        return period.get("value")
    periods = item.get("periods")
    if isinstance(periods, list) and len(periods) == 1 and isinstance(periods[0], dict):
        return periods[0].get("value")
    return None


def measures_by_key(data: dict[str, Any]) -> dict[str, str]:
    component = data.get("component")
    if not isinstance(component, dict):
        raise VerificationError("Missing component measures")
    records = object_records(component.get("measures"), "Invalid or missing measure records")
    values: dict[str, str] = {}
    seen: set[str] = set()
    for item in records:
        key = item.get("metric")
        if not isinstance(key, str):
            raise VerificationError("Invalid measure record")
        if key in seen:
            raise VerificationError(f"Duplicate measure: {key}")
        seen.add(key)
        value = measure_value(item)
        if key in NEW_COVERAGE and not isinstance(value, str):
            raise VerificationError(f"Invalid present new coverage measure: {key}")
        if isinstance(value, str):
            values[key] = value
    return values


def coverage_failures(values: dict[str, str], prefix: str) -> list[str]:
    # An explicit zero line denominator is required even when no new code exists.
    lines = number(values.get(prefix + "lines_to_cover"), prefix + "lines_to_cover")
    failures = []
    for denominator, uncovered in (
        ("lines_to_cover", "uncovered_lines"),
        ("conditions_to_cover", "uncovered_conditions"),
    ):
        total_key, missed_key = prefix + denominator, prefix + uncovered
        if denominator == "conditions_to_cover" and total_key not in values and not lines:
            if missed_key in values and number(values[missed_key], missed_key):
                raise VerificationError("Uncovered conditions lack their denominator")
            continue
        total = number(values.get(total_key), total_key)
        missed = number(values.get(missed_key), missed_key)
        if (
            missed > total
            or total != total.to_integral_value()
            or missed != missed.to_integral_value()
        ):
            raise VerificationError(f"Invalid coverage counters: {total_key}")
        if missed:
            failures.append(f"{missed_key}={missed}")
    percentage = prefix + "coverage"
    if lines and number(values.get(percentage), percentage) != 100:
        failures.append(f"{percentage} is below 100")
    return failures


def risk_failures(values: dict[str, str], conditions: list[dict[str, Any]]) -> list[str]:
    failures = []
    for key in ("sca_count_any_issue", "new_sca_count_any_issue"):
        actual = values.get(key)
        if actual is None:
            matches = [item for item in conditions if item.get("metricKey") == key]
            if len(matches) == 1:
                actual = matches[0].get("actualValue")
        if number(actual, key):
            failures.append(f"{key} is nonzero")
    return failures


def hotspot_failures(values: dict[str, str], prefix: str) -> list[str]:
    key = prefix + "security_hotspots"
    count = number(values.get(key), key)
    if count != count.to_integral_value():
        raise VerificationError("Invalid hotspot count")
    if not count:
        return []
    outstanding = number(
        values.get(prefix + "security_hotspots_to_review_status"),
        prefix + "security_hotspots_to_review_status",
    )
    if (
        outstanding
        or number(
            values.get(prefix + "security_hotspots_reviewed"), prefix + "security_hotspots_reviewed"
        )
        != 100
    ):
        return [prefix + "security hotspots are not fully reviewed"]
    return []


def new_code_coverage_evidence(
    values: dict[str, str],
    scope: dict[str, str] | None,
    native_inventory: dict[str, Any] | None,
) -> dict[str, str | int] | None:
    if (
        scope is None
        or "pullRequest" not in scope
        or any(key in values for key in NEW_COVERAGE)
        or native_inventory is None
    ):
        return None
    # Only main() supplies the successful current coverage_inventory() result.
    eligible = native_inventory.get("eligibleFiles")
    reported = native_inventory.get("reportedFiles")
    if (
        not isinstance(eligible, list)
        or not eligible
        or not all(isinstance(path, str) and path for path in eligible)
        or len(eligible) != len(set(eligible))
        or not isinstance(reported, list)
        or not all(path in reported for path in eligible)
    ):
        return None
    if coverage_failures(values, "") or number(values.get("lines_to_cover"), "lines_to_cover") == 0:
        return None
    # New code is a subset of overall code; zero overall misses proves it covered.
    return {
        "state": "covered-by-complete-overall-evidence",
        "basis": "complete-overall-coverage",
        "rawNewCoverageMetrics": "absent",
        "rawNewDenominators": "unknown",
        "rawNewCoveragePercentage": "unknown",
        "nativeEligibleFileCount": len(eligible),
    }


def policy_failures(
    values: dict[str, str],
    issues: list[dict[str, Any]],
    conditions: list[dict[str, Any]],
    *,
    scope: dict[str, str] | None = None,
    native_inventory: dict[str, Any] | None = None,
) -> list[str]:
    failures = coverage_failures(values, "")
    if new_code_coverage_evidence(values, scope, native_inventory) is None:
        failures.extend(coverage_failures(values, "new_"))
    failures.extend(risk_failures(values, conditions))
    failures.extend(hotspot_failures(values, ""))
    failures.extend(hotspot_failures(values, "new_"))
    if issues:
        failures.append(f"{len(issues)} Open/Confirmed/Accepted code issues")
    return failures


def inventory_page(
    data: dict[str, Any], field: str, previous_total: int | None
) -> tuple[list[dict[str, Any]], int]:
    batch = object_records(data.get(field), "Invalid inventory page")
    paging = data.get("paging")
    current_total = data.get("total")
    if isinstance(paging, dict):
        current_total = paging.get("total")
    if type(current_total) is not int or current_total < 0:
        raise VerificationError("Missing or unstable inventory total")
    if previous_total is not None and previous_total != current_total:
        raise VerificationError("Missing or unstable inventory total")
    return batch, current_total


def dependency_failures(risks: list[dict[str, Any]]) -> list[str]:
    active = 0
    for risk in risks:
        status = risk.get("status")
        if status not in ("OPEN", "CONFIRM", "ACCEPT", "SAFE", "FIXED"):
            raise VerificationError("Unknown dependency risk status")
        if status in ("OPEN", "CONFIRM", "ACCEPT"):
            active += 1
    return [f"{active} Open/Confirmed/Accepted dependency risks"] if active else []


def inventory_keys(batch: list[dict[str, Any]], seen: set[str]) -> None:
    for item in batch:
        key = item.get("key")
        if not isinstance(key, str) or key in seen:
            raise VerificationError("Duplicate or missing inventory identity")
        seen.add(key)


class RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        raise urllib.error.HTTPError(
            req.full_url, code, "Authenticated Sonar requests cannot redirect", headers, fp
        )


class Client:
    def __init__(self, token: str | None) -> None:
        self.token = token
        self.transport = urllib.request.build_opener(RejectRedirects())

    def read(self, endpoint: str, query: dict[str, str]) -> dict[str, Any]:
        headers = {}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        base = SCA_HOST + "/" if endpoint == SCA_ENDPOINT else HOST + "/api/"
        request = urllib.request.Request(
            base + endpoint + "?" + urllib.parse.urlencode(query),
            headers=headers,
        )
        try:
            with self.transport.open(request, timeout=30) as response:
                data = json.load(response)
        except urllib.error.HTTPError as error:
            raise VerificationError(f"{endpoint}: HTTP {error.code}; evidence unknown") from None
        except (urllib.error.URLError, TimeoutError, ValueError):
            raise VerificationError(f"{endpoint}: evidence unavailable or invalid") from None
        if not isinstance(data, dict):
            raise VerificationError(f"{endpoint}: expected an object")
        return data

    def pages(self, endpoint: str, field: str, query: dict[str, str]) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        total = None
        filters = query.copy()
        if endpoint == "issues/search":
            filters["organization"] = "signalsafesoftware"
        for page in range(1, 101):
            paging = (
                {"pageSize": "500", "pageIndex": str(page)}
                if endpoint == SCA_ENDPOINT
                else {"ps": "500", "p": str(page)}
            )
            data = self.read(endpoint, {**filters, **paging})
            if endpoint == SCA_ENDPOINT:
                metadata = data.get("page")
                if (
                    not isinstance(metadata, dict)
                    or type(metadata.get("pageIndex")) is not int
                    or metadata.get("pageIndex") != page
                    or type(metadata.get("pageSize")) is not int
                    or metadata.get("pageSize") != 500
                ):
                    raise VerificationError("Invalid dependency inventory pagination")
                data = {**data, "paging": metadata}
            batch, total = inventory_page(data, field, total)
            inventory_keys(batch, seen)
            items.extend(batch)
            if len(items) == total:
                return items
            if not batch or len(items) > total:
                raise VerificationError("Incomplete inventory pagination")
        raise VerificationError("Inventory exceeds supported pagination; review required")


def repository_path(root: Path, value: str) -> str:
    # abspath/normpath are lexical: no stat, symlink lookup or external file read.
    if not value or "\0" in value:
        raise VerificationError("A report or source path must be a nonempty filesystem path")
    anchor = Path(os.path.abspath(root))
    candidate = Path(os.path.abspath(os.path.join(anchor, value)))
    if not candidate.is_relative_to(anchor):
        raise VerificationError("Coverage path is outside the checkout")
    return candidate.relative_to(anchor).as_posix()


def directory_flags() -> int:
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def child_directory(parent: int, name: str, create: bool) -> int:
    if create:
        try:
            os.mkdir(name, mode=0o700, dir_fd=parent)
        except FileExistsError:
            # Reuse an existing directory; the guarded open below still validates it.
            pass
    return os.open(name, directory_flags(), dir_fd=parent)


@contextmanager
def repository_parent(root: Path, value: str, create: bool = False) -> Iterator[tuple[int, str]]:
    relative = repository_path(root, value)
    parts = Path(relative).parts
    if not parts:
        raise VerificationError("A report path must identify a file within the checkout")
    # Each callback captures its descriptor, including when traversal or the body fails.
    with ExitStack() as resources:
        parent = os.open(root, directory_flags())
        resources.callback(os.close, parent)
        for part in parts[:-1]:
            parent = child_directory(parent, part, create)
            resources.callback(os.close, parent)
        yield parent, parts[-1]


@contextmanager
def repository_file(root: Path, value: str) -> Iterator[TextIO]:
    with repository_parent(root, value) as (parent, name):
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            require_regular(stream)
            yield stream


def require_regular(stream: TextIO) -> None:
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        raise VerificationError("A report or source must be a regular checkout file")


def read_text(root: Path, value: str) -> str:
    with repository_file(root, value) as stream:
        return stream.read()


def output_path(root: Path, value: str) -> str:
    relative = repository_path(root, value)
    if ".git" in Path(relative).parts:
        raise VerificationError("Generated output cannot modify Git metadata")
    tracked = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"], text=True).split(
        "\0"
    )
    if relative in tracked:
        raise VerificationError("Generated output cannot replace tracked checkout work")
    return relative


def output_descriptor(parent: int, name: str) -> tuple[int, bool]:
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        return os.open(name, flags | os.O_CREAT | os.O_EXCL, mode=0o600, dir_fd=parent), True
    except FileExistsError:
        return os.open(name, flags, dir_fd=parent), False


@contextmanager
def output_file(root: Path, value: str) -> Iterator[tuple[TextIO, bool]]:
    relative = output_path(root, value)
    with repository_parent(root, relative, create=True) as (parent, name):
        descriptor, created = output_descriptor(parent, name)
        with os.fdopen(descriptor, "r+", encoding="utf-8") as stream:
            require_regular(stream)
            if os.fstat(stream.fileno()).st_nlink != 1:
                raise VerificationError("Generated output cannot replace a multiply-linked file")
            yield stream, created


def require_owned_output(stream: TextIO) -> None:
    try:
        document = json.load(stream)
    except ValueError:
        raise VerificationError(
            "Existing output is not an owned generated report; choose a new path"
        ) from None
    if (
        not isinstance(document, dict)
        or document.get("generatedBy") != GENERATED_BY
        or type(document.get("formatVersion")) is not int
        or document["formatVersion"] != FORMAT_VERSION
    ):
        raise VerificationError(
            "Existing output is not an owned generated report; choose a new path"
        )


def write_output(root: Path, value: str, result: dict[str, Any]) -> dict[str, Any]:
    document = {**result, "generatedBy": GENERATED_BY, "formatVersion": FORMAT_VERSION}
    with output_file(root, value) as (stream, created):
        if not created:
            require_owned_output(stream)
        stream.seek(0)
        stream.truncate(0)
        stream.write(json.dumps(document, indent=2) + "\n")
    return document


def source_exists(root: Path, value: str) -> bool:
    try:
        with repository_file(root, value):
            return True
    except FileNotFoundError:
        return False


def lcov_counter(line: str) -> None:
    kind, content = line.split(":", 1)
    values = content.split(",")
    index = LCOV_COUNTERS[kind]
    if len(values) <= index:
        raise VerificationError("Malformed native LCOV execution counter")
    value = values[index]
    if value == "-" or number(value, "LCOV execution count") == 0:
        raise VerificationError("Native LCOV contains an uncovered line, function or condition")


def add_lcov_counter(line: str, current: str | None, files: dict[str, int]) -> None:
    if current is None:
        raise VerificationError("LCOV counters precede the source identity")
    lcov_counter(line)
    files[current] += 1


def lcov_files(path: Path, root: Path) -> dict[str, int]:
    files: dict[str, int] = {}
    current = None
    for line in read_text(root, str(path)).splitlines():
        if line.startswith("SF:"):
            current = repository_path(root, line[3:])
            if not source_exists(root, current):
                raise VerificationError("LCOV source is absent from the checkout")
            files.setdefault(current, 0)
        elif line.startswith(("DA:", "BRDA:", "FNDA:")):
            add_lcov_counter(line, current, files)
    if not files:
        raise VerificationError("LCOV report contains no source records")
    return files


def cobertura_source(root: Path, filename: str, sources: list[ET.Element]) -> str:
    candidates = [filename]
    candidates.extend(os.path.join(source.text, filename) for source in sources if source.text)
    matches = set()
    for name in candidates:
        relative = repository_path(root, name)
        if source_exists(root, relative):
            matches.add(relative)
    if len(matches) != 1:
        raise VerificationError("Cobertura source path is absent or ambiguous")
    return next(iter(matches))


def cobertura_line(line: ET.Element) -> None:
    if number(line.get("hits"), "Cobertura line hits") == 0:
        raise VerificationError("Native Cobertura contains uncovered lines")
    if line.get("branch") == "true":
        match = re.fullmatch(r"[0-9.]+% \((\d+)/(\d+)\)", line.get("condition-coverage", ""))
        if not match or match[1] != match[2]:
            raise VerificationError("Native Cobertura contains uncovered or unknown conditions")


def cobertura_files(path: Path, root: Path) -> dict[str, int]:
    tree = ET.fromstring(read_text(root, str(path)))
    files: dict[str, int] = {}
    for item in tree.findall(".//class"):
        filename = item.get("filename")
        if not filename:
            raise VerificationError("Cobertura class has no filename")
        relative = cobertura_source(root, filename, tree.findall(".//sources/source"))
        lines = item.findall("./lines/line")
        for line in lines:
            cobertura_line(line)
        files[relative] = len(lines)
    if not files:
        raise VerificationError("Cobertura report contains no source records")
    return files


def is_test_or_declaration(path: str) -> bool:
    name = Path(path).name
    return (
        any(part in {"tests", "test", "__tests__"} for part in Path(path).parts)
        or name.startswith("test_")
        or name.endswith(("_test.py", ".d.ts", ".d.mts", ".d.cts"))
        or ".test." in name
        or ".spec." in name
    )


def reason_mapping(value: Any, diagnostic: str) -> dict[str, str]:
    if not isinstance(value, dict):
        raise VerificationError(diagnostic)
    reasons = {}
    for key, reason in value.items():
        if not isinstance(key, str) or not isinstance(reason, str) or len(reason.strip()) < 20:
            raise VerificationError(diagnostic)
        reasons[key] = reason
    return reasons


@dataclass(frozen=True)
class CoveragePolicy:
    reports: list[str]
    non_executable: dict[str, str]
    test_harnesses: dict[str, str]


def coverage_policy(root: Path, path: Path) -> CoveragePolicy:
    policy = json.loads(read_text(root, str(path)))
    if (
        not isinstance(policy, dict)
        or not isinstance(policy.get("reports"), list)
        or not policy["reports"]
    ):
        raise VerificationError("Coverage policy must name the real native reports")
    reports = []
    for report in policy["reports"]:
        if not isinstance(report, str):
            raise VerificationError("Invalid coverage report path")
        reports.append(repository_path(root, report))
    exceptions = reason_mapping(
        policy.get("nonExecutable", {}),
        "Non-eligible files require exact paths and substantive reasons",
    )
    harnesses = reason_mapping(
        policy.get("testHarnesses", {}),
        "Test harnesses require exact paths and substantive ownership reasons",
    )
    return CoveragePolicy(reports, exceptions, harnesses)


def executable_file(name: str) -> bool:
    if not name or Path(name).suffix not in EXECUTABLE_SUFFIXES or is_test_or_declaration(name):
        return False
    return not name.startswith(".codex/") or name.startswith(
        ".codex/skills/sonar-code-audit/scripts/"
    )


def executable_files(root: Path) -> set[str]:
    tracked = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"], text=True).split(
        "\0"
    )
    return {name for name in tracked if executable_file(name)}


def report_files(root: Path, reports: list[str]) -> dict[str, int]:
    reported: dict[str, int] = {}
    for report in reports:
        path = root / report
        if path.suffix == ".xml":
            reported.update(cobertura_files(path, root))
        else:
            reported.update(lcov_files(path, root))
    return reported


def require_native_files(eligible: set[str], reported: dict[str, int]) -> None:
    missing = sorted(eligible - set(reported))
    if missing:
        raise VerificationError(
            "Eligible tracked files absent from native coverage: " + ", ".join(missing)
        )
    empty = sorted(name for name in eligible if not reported[name])
    if empty:
        raise VerificationError(
            "Eligible executable files have empty native coverage records: " + ", ".join(empty)
        )


def property_values(root: Path) -> dict[str, list[str]]:
    properties = {}
    for line in read_text(root, "sonar-project.properties").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            properties[key.strip()] = [part.strip() for part in value.split(",") if part.strip()]
    return properties


def within(name: str, roots: list[str]) -> bool:
    return any(
        root == "." or name == root or name.startswith(root.rstrip("/") + "/") for root in roots
    )


@dataclass(frozen=True)
class SourceOwnership:
    properties: dict[str, list[str]]

    def classified_test(self, name: str) -> bool:
        inclusions = self.properties.get("sonar.test.inclusions", [])
        exclusions = self.properties.get("sonar.test.exclusions", [])
        return (
            within(name, self.properties.get("sonar.tests", []))
            and (
                not inclusions or any(fnmatch.fnmatchcase(name, pattern) for pattern in inclusions)
            )
            and not any(fnmatch.fnmatchcase(name, pattern) for pattern in exclusions)
        )

    def omitted(self, name: str) -> bool:
        excluded = (
            self.properties.get("sonar.exclusions", [])
            + self.properties.get("sonar.coverage.exclusions", [])
            + self.properties.get("sonar.test.inclusions", [])
        )
        return (
            not within(name, self.properties.get("sonar.sources", []))
            or any(fnmatch.fnmatchcase(name, pattern) for pattern in excluded)
            or self.classified_test(name)
        )

    def verify(self, eligible: set[str], harnesses: dict[str, str]) -> None:
        for name in harnesses:
            if not self.classified_test(name):
                raise VerificationError(
                    "Declared test harness is not classified as a Sonar test input"
                )
        omitted = [name for name in sorted(eligible) if self.omitted(name)]
        if omitted:
            raise VerificationError(
                "Eligible files omitted from Sonar source/coverage ownership: " + ", ".join(omitted)
            )


def coverage_inventory(root: Path, policy_path: Path) -> dict[str, Any]:
    policy = coverage_policy(root, policy_path)
    executable = executable_files(root)
    exceptions, harnesses = policy.non_executable, policy.test_harnesses
    if not (set(exceptions) | set(harnesses)) <= executable or set(exceptions) & set(harnesses):
        raise VerificationError("Coverage exceptions contain stale or non-executable paths")
    eligible = executable - set(exceptions) - set(harnesses)
    reported = report_files(root, policy.reports)
    require_native_files(eligible, reported)
    SourceOwnership(property_values(root)).verify(eligible, harnesses)
    return {
        "eligibleFiles": sorted(eligible),
        "reportedFiles": sorted(reported),
        "nonExecutable": exceptions,
        "testHarnesses": harnesses,
        "reports": policy.reports,
    }


def scanner_fields(text: str) -> dict[str, str]:
    fields = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            fields[key] = value
    return fields


def report_task(
    path: Path,
    project: str,
    scope: dict[str, str],
    default_branch: str | None = None,
    root: Path | None = None,
) -> dict[str, str]:
    checkout = Path.cwd() if root is None else root
    fields = scanner_fields(read_text(checkout, str(path)))
    if fields.get("serverUrl", "").rstrip("/") != HOST or fields.get("projectKey") != project:
        raise VerificationError("Scanner task server/project mismatch")
    task = fields.get("ceTaskId", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", task):
        raise VerificationError("Missing scanner task identity")
    url = urllib.parse.urlparse(fields.get("dashboardUrl", ""))
    query = urllib.parse.parse_qs(url.query)
    if url.scheme != "https" or url.netloc != "sonarcloud.io" or query.get("id") != [project]:
        raise VerificationError("Scanner dashboard scope mismatch")
    for key, value in scope.items():
        if query.get(key) != [value]:
            if (
                key == "branch"
                and value == default_branch
                and "branch" not in query
                and "pullRequest" not in query
            ):
                continue
            raise VerificationError("Scanner branch/pull-request scope mismatch")
    return fields


def revision_evidence(
    client: Client, project: str, scope: dict[str, str], revision: str
) -> dict[str, Any]:
    is_pr = "pullRequest" in scope
    endpoint = "project_pull_requests/list" if is_pr else "project_branches/list"
    data = client.read(endpoint, {"project": project})
    rows = data.get("pullRequests" if is_pr else "branches")
    field, value = ("key", scope["pullRequest"]) if is_pr else ("name", scope["branch"])
    matches = (
        [row for row in rows if isinstance(row, dict) and row.get(field) == value]
        if isinstance(rows, list)
        else []
    )
    if (
        len(matches) != 1
        or not isinstance(matches[0].get("commit"), dict)
        or matches[0]["commit"].get("sha") != revision
    ):
        raise VerificationError("Provider branch/PR revision differs from analyzed checkout")
    if not isinstance(matches[0].get("analysisDate"), str) or not matches[0]["analysisDate"]:
        raise VerificationError("Provider analysis timestamp is unavailable")
    return matches[0]


def collect(
    client: Client,
    project: str,
    scope: dict[str, str],
    task_id: str,
    revision: str,
    default_branch: str | None = None,
    read_client: Client | None = None,
    native_inventory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    provider = client if read_client is None else read_client
    before = revision_evidence(provider, project, scope, revision)
    if scope.get("branch") == default_branch and before.get("isMain") is not True:
        raise VerificationError("Git default branch is not the Sonar main branch")
    task = client.read("ce/task", {"id": task_id}).get("task")
    if (
        not isinstance(task, dict)
        or task.get("status") != "SUCCESS"
        or task.get("componentKey") != project
    ):
        raise VerificationError("Scanner task is not a successful analysis for this project")
    analysis = task.get("analysisId")
    if not isinstance(analysis, str) or not analysis:
        raise VerificationError("Scanner task lacks analysis identity")
    gate = client.read("qualitygates/project_status", {"analysisId": analysis}).get("projectStatus")
    if not isinstance(gate, dict) or not isinstance(gate.get("conditions"), list):
        raise VerificationError("Missing exact-analysis gate evidence")
    issues = provider.pages(
        "issues/search",
        "issues",
        {"componentKeys": project, "issueStatuses": "OPEN,CONFIRMED,ACCEPTED", **scope},
    )
    measures = provider.read(
        "measures/component", {"component": project, "metricKeys": ",".join(METRICS), **scope}
    )
    values = measures_by_key(measures)
    failures = policy_failures(
        values, issues, gate["conditions"], scope=scope, native_inventory=native_inventory
    )
    # Public metrics permit anonymous reads; the separate SCA service requires authentication.
    risk_reader = client if provider.token is None else provider
    risk_scope = {
        "pullRequestKey" if "pullRequest" in scope else "branchKey": next(iter(scope.values()))
    }
    risks = risk_reader.pages(SCA_ENDPOINT, "issuesReleases", {"projectKey": project, **risk_scope})
    failures.extend(dependency_failures(risks))
    if gate.get("status") != "OK":
        failures.append("Exact-analysis quality gate is not OK")
    after = revision_evidence(provider, project, scope, revision)
    if before != after:
        raise VerificationError(
            "Analysis scope changed during inventory collection; retry the scan"
        )
    result = {
        "project": project,
        "scope": scope,
        "revision": revision,
        "analysisId": analysis,
        "taskId": task_id,
        "task": task,
        "qualityGate": gate,
        "measures": values,
        "issues": issues,
        "dependencyRisks": risks,
        "revisionEvidence": after,
        "failures": failures,
        "inventoryEvidence": {
            "code": "paginated active statuses including Accepted",
            "hotspots": "explicit count and review measures",
            "dependencies": "explicit overall/new counts and paginated unfiltered risk statuses including Accepted",
        },
        "queriedAt": datetime.datetime.now(datetime.UTC).isoformat(),
    }
    evidence = new_code_coverage_evidence(values, scope, native_inventory)
    if evidence is not None:
        result["newCodeCoverageEvidence"] = evidence
    return result


def argument_paths(root: Path, args: argparse.Namespace) -> None:
    for path in (args.coverage_policy, args.task_file, args.output):
        repository_path(root, str(path))


def public_reader(project: str) -> Client | None:
    reader = Client(None)
    try:
        component = reader.read("components/show", {"component": project}).get("component")
    except VerificationError:
        return None
    if (
        isinstance(component, dict)
        and component.get("key") == project
        and component.get("qualifier") == "TRK"
        and component.get("visibility") == "public"
    ):
        return reader
    return None


def credential_clients(project: str) -> tuple[Client, Client]:
    token = os.environ.get("SONAR_TOKEN")
    if not token:
        raise VerificationError("SONAR_TOKEN is unavailable; analysis evidence is unknown")
    analysis = Client(token)
    read_token = os.environ.get("SONAR_READ_TOKEN")
    if read_token:
        return analysis, Client(read_token)
    return analysis, public_reader(project) or analysis


def checked_revision(revision: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise VerificationError("Expected a full Git revision")
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if actual != revision:
        raise VerificationError(
            "Verification revision differs from checkout; pass that revision to the scanner too"
        )


def failure_result(project: str, revision: str, error: Exception) -> dict[str, Any]:
    message = str(error) if isinstance(error, VerificationError) else type(error).__name__
    return {
        "project": project,
        "revision": revision,
        "failures": [message],
        "state": "unknown-or-invalid",
    }


def save_result(root: Path, output: Path, result: dict[str, Any]) -> dict[str, Any]:
    try:
        return write_output(root, str(output), result)
    except (VerificationError, OSError) as error:
        return failure_result(result["project"], result["revision"], error)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--branch")
    selection.add_argument("--pull-request")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--default-branch", required=True)
    parser.add_argument("--coverage-policy", type=Path, default=Path("sonar-coverage.json"))
    parser.add_argument("--task-file", type=Path, default=Path(".scannerwork/report-task.txt"))
    parser.add_argument("--output", type=Path, default=Path("sonar-verification.json"))
    return parser.parse_args()


def main() -> int:
    args = arguments()
    root = Path.cwd()
    try:
        argument_paths(root, args)
        checked_revision(args.revision)
        inventory = coverage_inventory(root, args.coverage_policy)
        analysis, reader = credential_clients(args.project)
        scope = {"pullRequest": args.pull_request} if args.pull_request else {"branch": args.branch}
        task = report_task(args.task_file, args.project, scope, args.default_branch, root)
        result = collect(
            analysis,
            args.project,
            scope,
            task["ceTaskId"],
            args.revision,
            args.default_branch,
            read_client=reader,
            native_inventory=inventory,
        )
        result["coverageInventory"] = inventory
    except (VerificationError, OSError, json.JSONDecodeError, ET.ParseError, UnicodeError) as error:
        result = failure_result(args.project, args.revision, error)
    result = save_result(root, args.output, result)
    print(
        json.dumps(
            {
                key: result.get(key)
                for key in ("project", "scope", "revision", "analysisId", "failures")
            },
            indent=2,
        )
    )
    return int(bool(result["failures"]))


if __name__ == "__main__":
    sys.exit(main())
