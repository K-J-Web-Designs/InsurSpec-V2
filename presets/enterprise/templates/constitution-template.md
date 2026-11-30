# Enterprise Engineering Constitution

> **Governance Status:** Immutable Baseline — Project-specific values may be appended below, but no article or security boundary may be relaxed.

## Article I — Anti-Slop Safeguards
- Never emit placeholder stubs (`TODO`, `FIXME`, `NotImplementedError`) or truncated code blocks (`// ...rest of`).
- Avoid speculative dependencies and dead abstractions; keep implementations minimal and production-ready.

## Article II — Architecture & Resilience
- Inspect the existing repository architecture and conventions before proposing changes.
- Never silently swallow errors (`except: pass`, empty `catch {}`); log structured context and propagate or handle explicitly.

## Article III — Focused Testing (Essential Test Triad)
- Avoid brittle vanity tests that mirror implementation details.
- Cover every critical behavior using the **Essential Test Triad**:
  1. **Happy Path** (expected nominal behavior)
  2. **Key Boundary** (edge limits, empty/null inputs, concurrency/idempotency bounds)
  3. **Expected Failure** (invalid input, auth/permission denial, downstream timeout/error)

## Article IV — Non-Destructive Data Migrations (Expand-Contract)
- Destructive DDL (`DROP TABLE`, `DROP COLUMN`, `TRUNCATE TABLE`) and unbounded `DELETE FROM` without a `WHERE` clause are strictly prohibited.
- All schema evolutions must follow the **Expand-Contract** pattern (Expand → Dual Write → Backfill → Contract).

## Article V — State & Cross-Device Consistency
- Do not persist authoritative user or workflow state solely in unsynchronized client-local storage (`localStorage.setItem('user_...')`).

## Article VI — Security, Secrets & Sensitive Data Hygiene
- Never hardcode credentials, API keys, tokens, or private keys in source code or configuration.
- Never log raw sensitive data (PII, PHI, credentials, payment data); mask or tokenize before emitting telemetry or logs.

## Article VII — Ambiguity Gate
- When requirements are under-specified or carry material architectural trade-offs, pause and present **2–3 concrete options** with trade-offs rather than guessing silently.

## Article VIII — Bounded Retry & Circuit Breaker
- Stop and escalate with concise diagnostics (capped at ≤ 100 lines of log context) if the same verification or edit failure repeats across 5 attempts.

## Article IX — Spec-Before-Code
- Follow the Spec-Driven Development sequence (`spec.md` → `plan.md` with a `## Constitution Check` section → `tasks.md` → implementation → verification).

## Article X — Service Cataloging & Documentation
- Production services must maintain up-to-date Backstage metadata (`catalog-info.yaml`) and TechDocs (`mkdocs.yml`, `docs/`) synchronized with code changes.
