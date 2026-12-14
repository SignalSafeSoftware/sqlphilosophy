# Package CI integration

Run the package's normal full-scope coverage commands and artifact/runtime/peer checks. `sonar-coverage.json` names the real LCOV/Cobertura files and exact genuinely non-executable/generated exceptions or genuinely test-only harness ownership with substantive ownership reasons. The guard enumerates tracked authored executable JS/TS/Python and Shell (`.sh`, `.bash`, `.zsh`), including scripts/config/examples and this shared checker, and fails missing or empty eligible records, uncovered native lines/conditions/functions, and Sonar source omissions/reclassification. Declaration-only/test inputs are not package executable-source coverage. Existing upstream skills outside this policy are separate owners; do not count their mirrored assets as package implementation.

Example policy (adapt report paths; do not invent exceptions):

```json
{
  "reports": ["coverage/lcov.info", "coverage/sonar-policy.xml"],
  "nonExecutable": {}
}
```

Run the shared checker suite with branch coverage, requiring 100%, before the Sonar scan. Use isolated tooling and the supplied hash-pinned `requirements.txt`:

```sh
python3 -m venv "$RUNNER_TEMP/sonar-policy"
"$RUNNER_TEMP/sonar-policy/bin/python" -m pip install --only-binary :all: --require-hashes -r .codex/skills/sonar-code-audit/requirements.txt
"$RUNNER_TEMP/sonar-policy/bin/python" -m coverage run --rcfile=/dev/null --branch --source=.codex/skills/sonar-code-audit/scripts --omit='*/test_verify_sonar.py' -m unittest discover -s .codex/skills/sonar-code-audit/scripts -p test_verify_sonar.py
"$RUNNER_TEMP/sonar-policy/bin/python" -m coverage report --rcfile=/dev/null --fail-under=100
"$RUNNER_TEMP/sonar-policy/bin/python" -m coverage xml --rcfile=/dev/null -o coverage/sonar-policy.xml
```

Give coverage its own `COVERAGE_FILE` (e.g. `$RUNNER_TEMP/sonar-policy.coverage`) so it cannot overwrite package Python coverage. Include `.codex/skills/sonar-code-audit/scripts/verify_sonar.py` and `.codex/skills/sonar-code-audit/requirements.txt` in `sonar.sources` so the checker and its pinned tooling dependency are indexed, and put the checker test in `sonar.tests`; append the new XML to existing `sonar.python.coverage.reportPaths`. Preserve all existing owned-language imports and source roots. Do not classify executable package helpers as tests to bypass coverage.

Pass the actual checkout revision explicitly to `sonar.scm.revision`. After that scan completes, invoke the shared verifier in the same required CI job:

```sh
python3 .codex/skills/sonar-code-audit/scripts/verify_sonar.py --project PROJECT_KEY --branch "$BRANCH" --default-branch "$DEFAULT_BRANCH" --revision "$(git rev-parse HEAD)"
```

For a PR replace `--branch` with `--pull-request "$PR_NUMBER"`; get the default branch from the trusted GitHub repository event metadata. Keep tokens in environment secrets. Upload `sonar-verification.json` and coverage reports even on failure. No missing token, skipped scan, fork eligibility guard or unknown provider result may turn the package's required completion check green. Do not create a privileged workflow to execute untrusted fork code.

The verifier reads the scanner task/exact analysis gate, before/after provider revision metadata, all active code pages including Accepted, raw coverage counters, explicit hotspot review status and overall/new SCA counts. It also paginates the unfiltered detailed dependency-risk inventory, rejecting Open, Confirmed and Accepted risks even when summary metrics are zero. Safe and Fixed records remain in the report for review. Unknown statuses, unavailable endpoints, malformed pages and incomplete pagination fail verification. Final qualification includes the actual merged Git default revision and fresh provider main analysis.

For PR scope only, when Sonar omits all four new-code coverage counters and
`new_coverage`, the verifier may report `newCodeCoverageEvidence` with basis
`complete-overall-coverage` and state `covered-by-complete-overall-evidence`.
It requires explicit integral overall line/condition counters, a positive line
denominator, both uncovered counts zero, overall coverage exactly 100, and the
current successful nonempty native inventory produced internally by
`coverage_inventory`. Sonar's [coverage metric definitions](https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/metric-definitions.md#coverage)
define new-code coverage over new or updated code within the overall covered
scope: zero overall misses therefore proves that subset covered. This does not
establish a new-code denominator or percentage, nor make new code not applicable.
Raw `measures` stays unchanged; the separate record leaves those values unknown.
Any present new coverage record keeps the existing numeric validation path;
malformed present records, partial evidence, branch omissions, incomplete native
ownership or incomplete overall evidence fail. Exact task/analysis, scope/revision
and before/after stability checks and all issue, hotspot, SCA and gate checks
remain required. No CLI flag or external witness can enable this proof.

The detailed inventory uses the vendor's [SCA API](https://api-docs.sonarsource.com/sonarqube-cloud/default/public-dependencyservice-v1-4), `https://api.sonarcloud.io/sca/issues-releases`, with explicit project and branch/PR keys. This endpoint is documented as unstable; schema changes must fail closed and be reconciled against vendor documentation and observed responses. Never send credentials to a documentation site's mock server. Read every status and severity without production-only filters; the summary metric does not document whether Accepted records are included.

## Bounded report I/O and credentials

Run the verifier on the repository's Linux CI runner. It validates every CLI and
coverage-file path lexically inside the actual checkout before filesystem access,
then uses descriptor-relative POSIX `O_NOFOLLOW` traversal. Report inputs and
source lookup do not follow symlinks, including links whose target is inside the
checkout. Absolute Cobertura source roots are supported when they remain inside
the checkout; normalize installed-artifact coverage paths before importing them.
All text report I/O uses UTF-8. The same checks apply to custom `--coverage-policy`,
`--task-file` and `--output` paths; an invalid path fails verification.

Generated output cannot target tracked files or Git metadata, follow symlinks,
or replace multiply-linked files. A fresh nested report path is supported. An
existing output can be replaced only when the same no-follow descriptor contains
the tool's `generatedBy: signalsafe-sonar-verifier` and integer `formatVersion: 1`
envelope. Unrelated files and old unmarked reports remain unchanged: choose a new
output path or deliberately preserve/rename an older artifact. A refused output
still prints the controlled failure and returns a nonzero exit status.

`SONAR_TOKEN` remains the analysis credential for the scanner task and its exact
quality gate. When an already-authorized `SONAR_READ_TOKEN` is available, the
verifier uses it for provider revision metadata, active issues, measures and the detailed SCA inventory.
Without it, the verifier first requests the exact project's public identity
without authentication. It uses anonymous read access only when Sonar explicitly
returns the same project key, project qualifier `TRK` and visibility `public`.
Missing, malformed, mismatched or non-public identity falls back to the existing
analysis credential; it never establishes that a private project is clean.
The scanner task and exact-analysis quality gate always require `SONAR_TOKEN`,
including public projects. This routing does not provision access or convert
denied/missing evidence into zero; all unavailable inventories continue to fail
verification. Keep credential values in environment secrets and never include
them in report files or diagnostic logs. An Execute Analysis-only token can
scan a private project while lacking the Browse permission needed for raw
coverage and dependency metrics. Such a project requires an already-authorized
reader before the complete CI verification can pass.

The separate SCA host requires authentication even for public projects. Detailed
risks use the authorized reader when configured, otherwise the existing analysis
credential; anonymous metric access never substitutes for this inventory. Both
hosts are fixed vendor destinations and authenticated redirects are rejected.

## Publication-policy integration

OIDC source and trusted-publisher inventory checks supplement these requirements.
Read [publishing enforcement](publishing-enforcement.md) when changing publication
workflows or expected/observed publisher contracts. Keep every shared executable
checker in the same native branch100 report and Sonar production inventory; run
all `test_verify_*.py` harnesses and classify those harnesses as tests. The full
registry freshness gate is required on publication paths; configuration-only
validation cannot establish a current registry inventory.
