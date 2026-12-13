# Dependency security

Maintainer: SignalSafeSoftware repository owners. Review this baseline monthly and
when workflows, package managers, default branches or publishing methods change.

## Protection baseline

- Dependabot alerts, dependency graph and automatic security updates are enabled.
- `.github/dependabot.yml` schedules version updates for the repository's owned
  manifests and workflows. Keep documented compatibility ignores; a major upgrade
  requires its normal coordinated migration.
- Every pull request runs `Dependency review`: GitHub dependency review (new high/critical vulnerabilities in runtime, development and unknown scopes).
- The required Python 3.12 check also audits every registry version in `uv.lock`,
  including development extras and platform-specific dependencies, against current
  advisories. This detects newly disclosed findings in unchanged dependencies.
  The complete audit complements Sonar's separate dependency-risk inventory and
  does not establish license clearance.
- Every trusted pull request and push runs Sonar and waits for its quality gate.
  The required `Smoke package` check fails when language checks, dependency audits
  or that trusted-ref gate fail; fork pull requests retain their existing
  no-secrets scan boundary.
- The default branch (`main`) uses the `Dependency protection`
  repository ruleset: pull requests, resolved conversations and required checks;
  deletion and force pushes are blocked. No routine bypass is configured.
- Independent review is required where the project's contribution instructions
  require it. The ruleset does not require an unavailable second maintainer's
  approval in this single-maintainer organization.

## Required check contexts

- `Checks (Python 3.12)`
- `Checks (Python 3.13)`
- `Dependency review`
- `Smoke package`
- `Tests (Python 3.12)`
- `Tests (Python 3.13)`

These names match GitHub Actions check contexts. After a workflow/job rename,
update the ruleset in repository Settings → Rules before relying on the new name.
Keep required workflows eligible for every pull request to the protected branch;
workflow-level path filters can otherwise leave required checks pending forever.

## Handling dependency updates

Inspect the release notes and dependency diff. Merge only after the required and
applicable checks pass. Major versions, peer/runtime changes and documented
compatibility exceptions require review and relevant integration verification;
no blanket Dependabot auto-merge is configured. Vulnerability alerts can exist
before a patch is available; enabling protection does not resolve that backlog.
Do not dismiss an alert merely to obtain a passing check.

## SQLAlchemy security minimum

SQLAlchemy 2.1.10 is the minimum supported 2.1 release. The maintainer's
[GHSA-r8f3-r58r-x62g advisory](https://github.com/sqlalchemy/sqlalchemy/security/advisories/GHSA-r8f3-r58r-x62g)
identifies releases before 2.1.10 as affected under specific identifier or inline
SQL rendering configurations. The [2.1.10 release](https://www.sqlalchemy.org/blog/2026/12/04/sqlalchemy-2.1.10-released/)
provides the supported fix. The manifest and generated lock require that release
without changing the package's repository or query contracts.

The December 13 full-lock pip-audit result was zero even while the lock selected
2.1.9. Maintainer advisories therefore remain independent evidence; a zero result
from one advisory service does not supersede a published affected-version range.

## Tool dependency review — 2026-12-13

The signed-in Sonar inventory reported four open records in 52 dependencies:
three against Docutils 0.23 and one against PyYAML 6.0.4. Sonar labeled these
transitive runtime dependencies. The resolved paths are development tooling:
`sqlphilosophy[dev] → twine 7.0.0 → readme-renderer 46.0 → docutils` and
`sqlphilosophy[dev] → bandit 1.9.4 → PyYAML`. These packages remain relevant to CI
security; their development scope alone does not resolve the findings.

### Docutils: released patch

Docutils 0.23.1 fixes CVE-2026-144965 (file embedding), CVE-2026-144963
(LaTeX output), and CVE-2026-144966 (HTML output). The upstream
[0.23.1 history](https://github.com/docutils/docutils/blob/master/docutils/HISTORY.rst#release-0231-2026-11-26)
records the fixes, and [PyPI](https://pypi.org/project/docutils/0.23.1/) provides
the released wheel and source archive. The installed readme-renderer dependency
range accepts the patch. The generated lock selects 0.23.1 and the development
dependency minimum requires at least that release without adding a library runtime
dependency. All other registry package records are preserved.

Sonar rates all three records Medium; their recorded CVSS scores are respectively
8.7, 8.2, and 5.3. The patch is applied regardless of which document renderer this
project currently uses. A fresh scan must confirm the provider's final statuses.

### PyYAML: current usage assessment

The [CVE-2026-142207 advisory](https://github.com/advisories/GHSA-q489-h3j7-j39m)
affects parsing of unbounded numeric YAML scalars, including `safe_load`.
Sonar records Medium risk and CVSS 6.9. Official
[PyPI metadata](https://pypi.org/project/PyYAML/) still identifies 6.0.4 as the
latest release, and no released patched version was identified during this
review. Using a SafeLoader does not patch the affected constructor.

The library and its examples, tests, and smoke helper expose no YAML input API.
A default installed wheel has neither PyYAML nor Docutils in its dependency
closure. The only locked PyYAML parent is Bandit. Its
[configuration implementation](https://github.com/PyCQA/bandit/blob/1.9.4/bandit/core/config.py)
calls the loader when a YAML configuration file is supplied; without a config
file it builds its defaults in memory. The checked-in CI command is
`bandit -r src -q -x ./tests,./.venv`, with no YAML configuration argument or
repository Bandit configuration file. Python source being audited is parsed as
Python syntax; it does not become a YAML document.

The exact configured scan was verified with all public YAML input loader
functions replaced by failing controls. It completed successfully. This source
trace and execution evidence support a version-specific Safe assessment for this
project's current usage, subject to independent review and the provider's normal
review process. The dependency remains unpatched in the inventory. Re-review if
the library accepts YAML, CI adds a YAML configuration/baseline input, or another
dependency introduces a reachable YAML parser. Parsing a checked-in executable
tool configuration also requires its own trusted-input review.

The build-system Wheel minimum is 0.46.2, excluding the versions affected by [CVE-2026-24049](https://github.com/pypa/wheel/security/advisories/GHSA-8rrh-rw8j-w5fx). The current normal build uses an already fixed tool version; this also makes the declared minimum safe.
