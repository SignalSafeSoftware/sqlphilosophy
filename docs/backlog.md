# sqlphilosophy · Engineering review backlog

18 December 2026 · [Scanned revision `4f9268041fcf`](https://github.com/SignalSafeSoftware/sqlphilosophy/commit/4f9268041fcf6f96adec530c4d350af3910a941f) · `main`

## How to review

Start with the highest severity below. This snapshot has 8 review items, 14 grouped job diagnostics and 100 individual GitHub Code Quality findings in the [separate checklist](code-quality-review-2026-12-18.md).

Check the linked evidence at the scanned revision before comparing current behavior. Each nested job checkbox covers repeated log lines in that job and step. Repetition does not establish multiple defects. Confidence is high that the recorded messages occurred. Impact remains a hypothesis until the suggested validation is complete.

Check a box only after recording the reviewer, date, decision and supporting link under the item. Keep deferred work unchecked with a reason and a review trigger. Retain existing warnings, thresholds and security controls during verification.

## Review order

- [Medium · 2](#medium-priority)
- [Low · 6](#low-priority)

## Medium priority

### PY-PATH · Verify Python extraction after the dynload warning

- [ ] **Medium · Review** — CodeQL reported “Failed to find dynload path”. Python 3 extraction continued. The warning alone cannot establish whether any import or file was missed.
- **Review** — Check the extractor version, interpreter search path and indexed project files. Compare source roots with the analysis inventory. If this is a hosted runner issue, record the runner image and upstream tracking link.
- **Verify** — Show a completed Python analysis for the same source roots and evidence that expected files were extracted. Keep the warning visible while an upstream fix is pending.

- [ ] `PY-PATH-01` · [Analyze (python) · 155484181458](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465455/job/155484181458) · `github/codeql-action/analyze` · 5 lines
- [ ] `PY-PATH-02` · [Analyze (python) · 155484182507](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465751/job/155484182507) · `github/codeql-action/analyze` · 5 lines

### QUALITY-ERROR · Review 24 Code Quality errors

- [ ] **Medium · Open** — [Individual findings and source links](code-quality-review-2026-12-18.md#py-undefined-export) cover 2 rules. GitHub’s severity is a triage signal. Confirm each item against current behavior.
- **Review** — Use the linked checkboxes to distinguish actual defects, intentional patterns, and findings that no longer apply. Preserve exported contracts and coverage.
- **Verify** — Reconcile every ID with its review decision and supporting check. Keep outstanding entries visible.

## Low priority

### PY-PROBE · Classify the Python 2 discovery message

- [ ] **Low · Review** — The discovery probe failed to find Python 2 before the scanner continued with Python 3. This can be normal on current runners.
- **Review** — Confirm this is an optional probe and that no repository task requires Python 2. Do not reinstall an obsolete interpreter.
- **Verify** — Link the successful Python 3 extraction and record the probe as expected if coverage is intact.

- [ ] `PY-PROBE-01` · [Analyze (python) · 155484181458](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465455/job/155484181458) · `github/codeql-action/analyze` · 1 line
- [ ] `PY-PROBE-02` · [Analyze (python) · 155484182507](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465751/job/155484182507) · `github/codeql-action/analyze` · 1 line

### PY-VERSION · Confirm the Python version used by CodeQL

- [ ] **Low · Review** — The discovery step selected Python 3 by default. Its minor version can differ from the package test runtime.
- **Review** — Compare the logged interpreter with the supported Python versions and syntax in the scanned files.
- **Verify** — Record the selected interpreter and confirm that extraction had no unsupported syntax or missing files.

- [ ] `PY-VERSION-01` · [Analyze (python) · 155484181458](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465455/job/155484181458) · `github/codeql-action/analyze` · 1 line
- [ ] `PY-VERSION-02` · [Analyze (python) · 155484182507](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395465751/job/155484182507) · `github/codeql-action/analyze` · 1 line

### QUALITY-NOTE · Review 73 Code Quality notes

- [ ] **Low · Open** — [Individual findings and source links](code-quality-review-2026-12-18.md#py-ineffectual-statement) cover 6 rules. GitHub’s severity is a triage signal. Confirm each item against current behavior.
- **Review** — Use the linked checkboxes to distinguish actual defects, intentional patterns, and findings that no longer apply. Preserve exported contracts and coverage.
- **Verify** — Reconcile every ID with its review decision and supporting check. Keep outstanding entries visible.

### QUALITY-WARNING · Review 3 Code Quality warnings

- [ ] **Low · Open** — [Individual findings and source links](code-quality-review-2026-12-18.md#py-file-not-closed) cover 2 rules. GitHub’s severity is a triage signal. Confirm each item against current behavior.
- **Review** — Use the linked checkboxes to distinguish actual defects, intentional patterns, and findings that no longer apply. Preserve exported contracts and coverage.
- **Verify** — Reconcile every ID with its review decision and supporting check. Keep outstanding entries visible.

### SIGNATURE · Verify the scanner signing key

- [ ] **Low · Review** — GPG reported a locally uncertified signing key during scanner installation. An uncertified trust chain alone does not establish a bad signature.
- **Review** — Check the action revision, the successful signature result and the fingerprint against the publisher’s documented key. Keep the signature check enabled.
- **Verify** — Record the verified signer and action revision. Escalate a mismatch or a failed signature before running the scanner again.

- [ ] `SIGNATURE-01` · [Scan · 155485500205](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155485500205) · `SonarSource/sonarqube-scan-action` · 1 line

### UV · Make uv selection reproducible

- [ ] **Low · Review** — The setup action could not infer a version and fell back to latest. A runner refresh can change the installer between otherwise identical runs.
- **Review** — Check the working directory and current project policy for uv. Prefer an existing supported version declaration over adding a second pin.
- **Verify** — Record the resolved version and confirm a clean locked install and the same validation jobs.

- [ ] `UV-01` · [Checks (Python 3.12) · 155484176563](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484176563) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-02` · [Checks (Python 3.13) · 155484177062](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484177062) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-03` · [Checks (Python 3.15) · 155484176871](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484176871) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-04` · [Smoke package · 155486461536](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155486461536) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-05` · [Tests (Python 3.12) · 155484177107](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484177107) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-06` · [Tests (Python 3.13) · 155484176982](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484176982) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line
- [ ] `UV-07` · [Tests (Python 3.15) · 155484177056](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406/job/155484177056) · `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` · 1 line

## Evidence and limits

The scan recorded 3 successful runs at this revision. Failing open PRs numbered 0. GitHub reported 0 open Dependabot security alerts. Job links may require repository access. A successful workflow can contain retries, scanner errors or intentionally skipped checks.

[SonarCloud evidence](https://github.com/SignalSafeSoftware/sqlphilosophy/actions/runs/50395466406) for `SignalSafeSoftware_sqlphilosophy` matched the scanned branch and commit. The gate passed with 3610 measured lines and 970 conditions. The report showed zero uncovered lines or conditions, zero code issues and zero security hotspots. Dependency dispositions included 8 fixed and 0 marked safe. These results apply to the analyzed scope only.

## Review record

| Item ID | Reviewer and date | Decision or next review trigger | Evidence |
| --- | --- | --- | --- |
| | | | |
