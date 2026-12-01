
---

## Enterprise Add-On: Deterministic Compliance Gate & Receipt

Before declaring `Converged`:
1. Run `specify compliance review` to audit the git diff against the 10-Article Enterprise Constitution.
2. Run `specify skill audit` if any project-local skills were added or modified.
3. Run `specify compliance verify --sign` to verify workspace compliance and emit the HMAC-SHA256 signed `COMPLIANCE_RECEIPT.json`.
