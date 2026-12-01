---
description: "Analyze cross-team blast radius across APIs, database schemas, event contracts, and Backstage entities."
---

# Cross-Team Blast Radius & Impact Analysis

## Goal
Identify every downstream consumer, contract, schema dependency, and owning team affected by a proposed change before implementation.

## Steps
1. Inspect modified or targeted API schemas (OpenAPI/GraphQL/Protobuf), database migrations, event payloads, and `catalog-info.yaml` (`dependsOn`, `providesApis`, `consumesApis`).
2. Classify each impacted surface as:
   - **Backward-Compatible (Additive)**
   - **Potentially Breaking (Requires Expand-Contract & Consumer Notice)**
3. Produce a concise **Blast Radius Matrix** listing impacted contracts, owning teams, required contract tests (e.g., Pact), and rollout sequencing.
4. Pause at a human review gate if any external team's contract falls in the breaking blast radius.
