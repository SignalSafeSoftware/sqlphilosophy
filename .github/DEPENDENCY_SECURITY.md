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
