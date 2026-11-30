---
description: "Discover repository architecture, entry points, integrations, and sensitive-data surfaces for a brownfield codebase."
---

# Analyze Existing Repository (Brownfield Discovery)

## Goal
Ground your understanding of an existing codebase in deterministic facts before writing any specification or refactoring plan.

## Steps
1. Run the repository analyzer script (`.specify/extensions/brownfield/scripts/analyze_repo.py` or inspect the repository structure directly) to inventory:
   - Programming languages, frameworks, and build/test commands
   - Service entry points, API routes, event consumers, and database migrations
   - External integrations (REST/gRPC/Kafka/queues/databases) and Backstage metadata (`catalog-info.yaml`)
   - Sensitive-data / PII surfaces (fields, logs, storage layers)
2. Summarize findings concisely in `docs/ARCHITECTURE_BASELINE.md` (or update existing architecture docs).
3. Recommend relevant Skills Factory playbooks by running `specify skill route --text "<summary of stack & domain>"`.
