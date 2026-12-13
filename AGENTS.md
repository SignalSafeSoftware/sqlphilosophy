# Package development

<!-- shared-sonar-policy:start -->

## Required Sonar and dependency verification

Before completing package code, configuration or dependency changes, read and
follow the
[shared Sonar code and dependency audit](.codex/skills/sonar-code-audit/SKILL.md).
This is a required completion and merge check, even when CI and the quality
gate pass.

Use fresh evidence for the final revision and inspect code issues, security
hotspots and the separate dependency-risk inventory, including new advisories
against unchanged dependencies. Cover owned languages/manifests and
direct/transitive production/development dependencies. Fix new in-scope findings
or record a justified, properly reviewed disposition; explicitly report remaining
risks and unavailable verification. Preserve stronger existing gates and run the
owning package's required checks. A skill instruction or passing gate does not
establish that the actual findings were reviewed.
<!-- shared-sonar-policy:end -->
