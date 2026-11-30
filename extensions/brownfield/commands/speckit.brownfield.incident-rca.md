---
description: "Triage a production stack trace, error log, or dead-letter queue (DLQ) event and propose a safe, verified fix."
---

# Production Incident Root Cause Analysis (RCA)

## Goal
Rapidly diagnose a production failure using evidence from logs/stack traces and propose a minimal, non-breaking fix with regression proof.

## Steps
1. Parse the provided stack trace, error payload, or DLQ message (redact any sensitive values/PII before writing notes).
2. Trace the failing execution path in the repository to isolate the root cause vs. contributing symptoms.
3. Propose:
   - **Immediate Mitigation** (rollback, feature flag, DLQ replay guard, or circuit breaker)
   - **Minimal Code Fix** with a failing reproduction test that passes after the fix
4. Run `specify compliance review` on the proposed fix to guarantee zero secret/PII leaks or unsafe shortcuts.
