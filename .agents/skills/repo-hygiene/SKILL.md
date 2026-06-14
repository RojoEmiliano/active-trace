---
name: repo-hygiene
description: "Trigger: repo hygiene, clean up files, stray files, messy structure, duplicate files, project organization. Audit the full project structure across frontend, backend, infra, and tests. Find structural problems and duplication. Report first, fix only after confirmation."
license: Apache-2.0
metadata:
  author: gentleman-programming
  version: "2.0"
---

## Activation Contract

Activate when the user wants a structural audit of the project — stray files, duplication, misplaced artifacts, or organizational inconsistencies across any layer.

## Hard Rules

- Read CLAUDE.md and the project stack before auditing. Context determines what's a problem.
- Never delete or move anything without explicit user confirmation.
- Report findings as problems with reasoning, not just file lists.
- Propose concrete fixes. Wait for approval before acting.

## Execution Steps

1. **Understand the project** — read `CLAUDE.md` to internalize the stack, module conventions, and directory contracts.

2. **Survey the full tree** — scan frontend, backend, infra, and test directories. Look for:
   - Files that don't belong where they are (wrong layer, wrong directory, accidental artifacts)
   - Duplication: same config, same logic, same template in multiple places
   - Structural drift: modules that don't follow the established convention
   - Dead files: configs, examples, or artifacts with no clear owner or purpose

3. **Report** — group findings by layer (backend / frontend / infra / tests / root). For each:
   - What the problem is
   - Why it matters (broken tooling, confusion, security risk, drift)

4. **Propose fixes** — exact paths, exact actions (delete / move / merge). No ambiguity.

5. **Confirm** — ask the user which fixes to apply. Wait.

6. **Execute** — apply confirmed fixes, show each command.
