---
description: "Generate a non-breaking Expand-Contract refactoring plan for an existing module or service."
---

# Refactor Plan (Expand-Contract)

## Goal
Plan structural improvements, dependency upgrades, or schema/API migrations without breaking live consumers or losing data.

## Steps
1. Identify the target scope and confirm characterization tests exist (if not, recommend running `/speckit.brownfield.characterize` first).
2. Structure the plan into strict **Expand-Contract** phases:
   - **Expand**: Introduce new interfaces, fields, or parallel implementations alongside existing ones.
   - **Verify / Dual-Run**: Validate parity via characterization and contract tests.
   - **Switch**: Migrate callers or feature-flag traffic safely.
   - **Contract**: Deprecate legacy paths without destructive DDL (`DROP TABLE`/`DROP COLUMN`).
3. Include a `## Constitution Check` section and run `specify compliance audit-plan` before generating tasks.
