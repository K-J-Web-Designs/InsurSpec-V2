# InsurSpec-V2 (Enterprise Spec Kit Distribution)

**Governed Spec-Driven Development, Editable Core Workflow Prompts, a 26-Skill Enterprise & Insurance Skills Factory, Deterministic Compliance Gates, and Brownfield Modernization — built on a clean fork of [GitHub Spec Kit](https://github.com/github/spec-kit).**

InsurSpec-V2 keeps the pure `specify` CLI and leaves upstream Spec Kit's core templates (`spec-template.md`, `plan-template.md`, `tasks-template.md`) untouched so upstream improvements merge cleanly. All main workflows are **domain-agnostic** for any enterprise engineering team (platform, shared services, web, data, security), while specialized insurance playbooks live in opt-in, dynamically routed skills inside the **Skills Factory**.

---

## What InsurSpec-V2 Adds on Top of GitHub Spec Kit

| Capability | CLI / Mechanism | Purpose |
| :--- | :--- | :--- |
| **Editable Core Prompts & Setups** | `specify prompt list\|show\|eject\|diff\|sync\|reset` | Inspect, eject, edit, diff, and re-sync any of the 9 core SDD prompts (`specify`, `plan`, `tasks`, etc.) or workflow YAML files (`workflow:enterprise`) directly to Copilot & Claude Code. |
| **Governed Skills Factory** | `specify skill list\|get\|add\|remove\|route\|sync\|audit` + MCP | 26 bundled `SKILL.md` playbooks (**16 general `enterprise`** + **10 opt-in `insurance`**), deterministic `SkillRouter`, Constitutional Inviolability Gate (blocks governance bypass & OWASP AST10 injections), and lazy IDE sync. |
| **Deterministic Compliance Engine** | `specify compliance audit-plan\|review\|verify\|install-hooks` + MCP | Code-enforced 10-Article Enterprise Constitution auditing `plan.md`, source files, `git diff`, and Backstage `catalog-info.yaml` / `mkdocs.yml`, plus HMAC-SHA256 signed `COMPLIANCE_RECEIPT.json`. |
| **Generalized Enterprise Preset** | `presets/enterprise/` (`--preset enterprise`) | 10-Article Enterprise Constitution + append overlays for core workflow prompts while preserving stock upstream `spec-template.md`, `plan-template.md`, and `tasks-template.md`. |
| **Brownfield & Legacy Extension** | `extensions/brownfield/` (`specify extension add brownfield`) | 6 modernization commands (`analyze-repo`, `audit-legacy`, `refactor-plan`, `characterize`, `impact`, `incident-rca`) + deterministic `scripts/analyze_repo.py`. |
| **Hybrid Enterprise Workflow & Bundle** | `workflows/enterprise/` & `bundles/enterprise/` | Combines IDE agent steps with deterministic `specify compliance` and `specify skill` shell gates, bundled into `core_pack` for offline/air-gapped enterprise environments. |

---

## Quickstart

### 1. Install `specify` from This Repository
Requires Python 3.11+ and a supported IDE coding agent (GitHub Copilot in VS Code, Claude Code, etc.):

```bash
git clone https://github.com/K-J-Web-Designs/InsurSpec-V2.git
cd InsurSpec-V2
python -m venv .venv
source .venv/bin/activate        # On Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[test]"
specify --version
```

### 2. Initialize a Project with the Enterprise Preset
```bash
# VS Code + GitHub Copilot (default skills layout)
specify init my-service --integration copilot --preset enterprise
cd my-service

# Or for Claude Code
specify init my-service --integration claude --preset enterprise
```

### 3. Run the Core SDD Workflow (in Your IDE Chat)
Open the project in VS Code Copilot or Claude Code and run the core workflow commands one step at a time (reviewing each artifact before continuing):

```text
/speckit-constitution     # Establish or refine the 10-Article Enterprise Constitution
/speckit-specify          # Create spec.md (+ Ambiguity Triage & skill routing)
/speckit-clarify          # Resolve Ambiguity Triage questions with 2-3 concrete options
/speckit-plan             # Create plan.md (+ Constitution Check & Backstage verification)
/speckit-tasks            # Decompose into Essential Test Triad tasks
/speckit-implement        # Implement tasks with routed on-demand skills
/speckit-converge         # Run final compliance review & sign COMPLIANCE_RECEIPT.json
```

> **Tip:** In Claude Code, slash commands use dots (`/speckit.plan`, `/speckit.tasks`) or hyphens depending on whether commands or skills mode is active. See [docs/reference/agentic-sdd.md](docs/reference/agentic-sdd.md) for the full command reference.

---

## Editing Core Workflow Prompts & Workflow Setups

You can customize any core SDD prompt (`constitution`, `specify`, `clarify`, `plan`, `tasks`, `checklist`, `analyze`, `implement`, `converge`) or workflow YAML (`workflow:enterprise`, `workflow:speckit`) per project without modifying upstream files:

```bash
# See all core prompts & workflows and which layer supplies each
specify prompt list

# Inspect the effective composed prompt
specify prompt show plan

# Eject a prompt (or --all) into .specify/templates/overrides/ for direct editing
specify prompt eject plan
specify prompt eject workflow:enterprise

# Compare your edits against the preset/core baseline
specify prompt diff plan

# Re-materialize your edits into Copilot (.github/skills/) and Claude (.claude/)
specify prompt sync

# Remove a local override and restore the baseline
specify prompt reset plan
```

---

## Using the Governed Skills Factory

The Skills Factory ships **26 bundled `SKILL.md` playbooks** cleanly split so non-insurance teams never get insurance jargon:

- **General Enterprise & Platform (`--domain enterprise`, 16 skills)**:
  - *Data & APIs*: `expand-contract-db-migrator`, `temporal-data-versioning`, `backward-compat-api-guard`
  - *Resilience*: `idempotent-event-consumer`, `dead-letter-circuit-breaker`, `saga-orchestration-builder`
  - *Security, Compliance & Platform*: `phi-pii-token-masker`, `sox-glba-control-enforcer`, `static-secret-scanner`, `audit-trail-lineage`, `adr-architectural-decision`, `backstage-techdocs-cataloger`
  - *Testing & Legacy*: `test-triad-generator`, `contract-test-pact-author`, `sonarqube-quality-gate-pass`, `mainframe-copybook-parser`
- **Opt-In Insurance Domain (`--domain insurance`, 10 skills)**:
  - `fnol-claims-intake`, `policy-lifecycle-engine`, `rating-algorithm-transpiler`, `actuarial-model-wrapper`, `reinsurance-treaty-allocator`, `insurance-fraud-signal-mesh`, `acord-standard-parser`, `edifact-x12-translator`, `pas-adapter-generator`, `state-filing-doc-synthesizer`

### CLI Commands
```bash
# Browse skills by domain or category
specify skill list --domain enterprise
specify skill list --domain insurance

# Inspect a skill
specify skill get expand-contract-db-migrator

# Auto-route from spec.md (or --text) and sync ONLY matched skills to your IDE
specify skill route
specify skill route --text "Zero-downtime Postgres migration with Kafka consumer" --sync

# Manually sync specific skills or a whole domain to Copilot / Claude
specify skill sync --skill expand-contract-db-migrator --skill test-triad-generator --integration copilot
specify skill sync --domain insurance --integration all

# Author or import a custom project skill (gated by the Constitutional Inviolability Gate)
specify skill add api-rate-limiter --description "Enforce Redis token-bucket rate limiting"
specify skill audit --include-bundled
```

Once synced into `.github/skills/<name>/SKILL.md` or `.claude/skills/<name>/SKILL.md`, Copilot and Claude Code discover them lazily without bloating `AGENTS.md`.

---

## Installing & Invoking Extensions (Brownfield, Bugfix, Assess)

Install bundled extensions from your project terminal:

```bash
# Generalized Brownfield & Legacy Modernization extension
specify extension add brownfield

# Optional upstream Spec Kit extensions
specify extension add bug
specify extension add assess
```

Then invoke the brownfield commands in your IDE chat (Copilot uses hyphens `-`; Claude Code uses dots `.`):

| Copilot Slash Command | Purpose |
| :--- | :--- |
| `/speckit-brownfield-analyze-repo` | Deterministic repo discovery (languages, entry points, sensitive-data surfaces) |
| `/speckit-brownfield-audit-legacy` | Non-blocking Constitution & secret baseline scan (`docs/LEGACY_AUDIT.md`) |
| `/speckit-brownfield-refactor-plan` | Non-breaking Expand-Contract refactoring plan |
| `/speckit-brownfield-characterize` | Golden-master characterization tests before refactoring legacy code |
| `/speckit-brownfield-impact` | Cross-team blast radius across APIs, schemas, and Backstage entities |
| `/speckit-brownfield-incident-rca` | Production stack trace / DLQ triage and minimal verified fix |

---

## Deterministic Compliance Gates & Signed Receipts

Enforce the 10-Article Enterprise Constitution in deterministic Python code (no LLM required):

```bash
# Audit plan.md for Constitution Check, destructive DDL, and secrets
specify compliance audit-plan

# Audit git diff added lines (anti-slop, silent except/catch, DROP/TRUNCATE, secrets, unmasked PII logs)
specify compliance review
specify compliance review --staged

# Run full workspace verification & emit HMAC-SHA256 signed COMPLIANCE_RECEIPT.json
# Set SPECIFY_AUDIT_SECRET in CI for enterprise HMAC signing
specify compliance verify --sign --require-backstage

# Install a git pre-commit hook running compliance review + skill audit
specify compliance install-hooks
```

---

## Durable Workflow Event Logs

Every Spec Kit workflow run (`WorkflowEngine`) and governance check (`specify compliance verify`) automatically streams into an append-only, SHA-256 hash-chained log at `.specify/events/events.jsonl` with automatic secret/PII redaction before persistence:

```bash
# List durable events (supports positional slicing via --after-seq and --limit)
specify event-log list --limit 20
specify event-log list --run-id <run-id>

# List recorded workflow runs and reconstruct any run deterministically from raw events
specify event-log runs
specify event-log replay <run-id>

# Verify monotonic sequence numbers and SHA-256 hash chain integrity (detects tampering)
specify event-log verify

# Record a custom durable milestone event (secrets/PII are redacted automatically)
specify event-log emit gate.approved --run-id <run-id> --data '{"approver": "alice"}'
```

---

## MCP Server Integration

Spec Kit's built-in stdio MCP server (`specify mcp`) exposes both upstream Spec Kit tools and all InsurSpec-V2 Skills Factory, Compliance, and Durable Event Log tools on demand:

- **Skills Factory MCP Tools**: `specify_skill_list`, `specify_skill_get`, `specify_skill_route`, `specify_skill_audit`
- **Compliance MCP Tools**: `specify_compliance_audit_plan`, `specify_compliance_review`, `specify_compliance_verify`
- **Durable Event Log MCP Tools**: `specify_event_log_list`, `specify_event_log_replay`, `specify_event_log_verify`, `specify_event_log_emit`

---

## Running Tests & Linting

```bash
pytest tests/test_prompts_editable.py tests/test_skills_factory.py tests/test_compliance_engine.py tests/test_enterprise_bundle.py -v
ruff check src/specify_cli/prompts src/specify_cli/skills_factory src/specify_cli/compliance
```

---

## Upstream Attribution & License

InsurSpec-V2 is built on [GitHub Spec Kit](https://github.com/github/spec-kit) and is [MIT licensed](./LICENSE). For upstream Spec Kit documentation, see [docs/index.md](docs/index.md) and [docs/reference/agentic-sdd.md](docs/reference/agentic-sdd.md).
