
---

## Enterprise Add-On: Constitution Check & Service Catalog Gate

1. Ensure `plan.md` includes a `## Constitution Check` section confirming non-destructive Expand-Contract data changes (Article IV), secret/PII hygiene (Article VI), and Backstage `catalog-info.yaml` / TechDocs synchronization (Article X, when applicable).
2. Run `specify compliance audit-plan <plan-path>` (or call `specify_compliance_audit_plan`) and resolve any blocking errors before moving to `/speckit.tasks`.
