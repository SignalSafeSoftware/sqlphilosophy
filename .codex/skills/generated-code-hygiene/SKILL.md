---
name: generated-code-hygiene
description: Keep reproducible generated code, build products and test artifacts out of Git. Use when preparing a commit, reviewing generated files in a diff, or changing generators, output directories, ignore rules or artifact tracking in projects and packages.
---

# Generated code hygiene

Track the source inputs, generator, configuration and reproducible commands. Keep disposable outputs local or in build artifacts by default. Apply this to tool-produced files, regardless of who wrote the source.

## Determine what belongs in Git

- Check the owning repository and package instructions, tracked paths, build scripts, CI and consumers. Identify the producer and how a clean checkout obtains the output. A filename, directory or generated header alone is insufficient evidence.
- Exclude reproducible bundles, emitted declarations, compiled code, generated clients, caches, coverage and test reports unless the owner requires them in version control. Keep handwritten declarations and source assets visible.
- Preserve required lockfiles, migrations, reviewed snapshots, fixtures, pinned tooling and versioned contracts. For required generated files, change the authoritative input, use the owner's generator and run its drift check. Never hand-edit generated output to make a check pass.
- Keep Git tracking separate from distribution. A package may need compiled files in its published archive even when Git ignores them.

## Before committing or reviewing

Inspect the actual proposed change, including new files. Use `git status --short --untracked-files=all` and `git diff --cached --name-status` before committing, or inspect the full base-to-head diff for a review. Check suspicious paths with `git ls-files -- <path>` and `git check-ignore -v --no-index -- <path>`. Ignore rules do not untrack files.

Stage intended paths explicitly. Leave disposable output out of the commit. Preserve pre-existing edits and staged work. If another person's staged output would be included, isolate the intended commit or report the conflict. Reviews stay read-only.

## When changing tracking policy

Use narrow, repository-owned ignore rules. Check a generated example and a nearby authored file. Avoid blanket patterns such as `*.js`, `*.d.ts` or `*.json`. Keep generation available before the first consumer in development, CI and packaging.

Only untrack existing output within an authorized cleanup. First verify regeneration in a clean, isolated checkout without relying on old files. Preserve required drift, security and coverage checks. Verify the affected build and, for distributed files, inspect the packed artifact. Do not delete local work or rewrite history.

Recheck the proposed diff after generation. Report any unexpected tracked output, required exceptions and verification gaps. A skill guides Codex. Claim repository enforcement only when a hook or CI check actually enforces the policy.
