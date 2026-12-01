---
description: "Run a non-blocking Enterprise Constitution & secret hygiene baseline scan and generate docs/LEGACY_AUDIT.md."
---

# Audit Legacy Codebase (Non-Blocking Baseline)

## Goal
Establish a factual compliance and technical-debt baseline for an existing repository without blocking day-one onboarding.

## Steps
1. Run `specify compliance verify --json` to collect deterministic findings across all 10 Constitutional articles (anti-slop, silent exception swallowing, destructive SQL, hardcoded secrets, unmasked sensitive-data logging, and Backstage cataloging).
2. Run `specify skill audit` if project-local skills exist.
3. Group findings by severity (Critical Security/Secrets → Data Safety → Resilience → Cataloging) and write a prioritized remediation roadmap to `docs/LEGACY_AUDIT.md`.
4. Do **not** modify production code during this audit; hand off high-priority items to `/speckit.brownfield.refactor-plan` or `/speckit.specify`.
