
---

## Enterprise Add-On: On-Demand Skills & Safe Execution

1. Load only the Skills Factory playbooks routed for this feature (`specify skill route --sync` or `specify_skill_get` via MCP) to keep context lean.
2. Enforce non-destructive Expand-Contract edits, structured error handling, and zero hardcoded secrets or unmasked sensitive data in logs.
3. If the same test or build failure repeats 5 times, pause and escalate with ≤ 100 lines of focused diagnostics (Article VIII).
