# Enterprise Governed SDD & Brownfield Bundle

Installs a generalized, domain-agnostic enterprise engineering setup on top of Spec Kit:

- **Preset (`enterprise`)**: 10-Article Enterprise Constitution + editable workflow prompt add-ons (leaves upstream `spec-template.md`, `plan-template.md`, and `tasks-template.md` untouched).
- **Extension (`brownfield`)**: `analyze-repo`, `audit-legacy`, `refactor-plan`, `characterize`, `impact`, and `incident-rca`.
- **Workflow (`enterprise`)**: Hybrid SDD pipeline combining IDE agent commands with deterministic `specify compliance` and `specify skill` shell gates.

## Install

```bash
specify init my-service --integration copilot
cd my-service
specify bundle add --dev ./bundles/enterprise
```

## Customize Core Prompts & Skills

```bash
# Inspect and eject any core prompt or workflow YAML for direct editing
specify prompt list
specify prompt eject specify
specify prompt sync

# Discover, author, route, and sync domain or platform skills
specify skill list --domain enterprise
specify skill list --domain insurance
specify skill route --sync
```
