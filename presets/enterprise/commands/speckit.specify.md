
---

## Enterprise Add-On: Ambiguity Triage & Skills Discovery

1. If any requirement is under-specified or involves non-trivial architectural or compliance trade-offs, list it clearly under an `## Ambiguity Triage` section at the end of `spec.md` so `/speckit.clarify` can resolve it before planning.
2. After writing `spec.md`, run `specify skill route <spec-path>` (or call the `specify_skill_route` MCP tool) to discover relevant Skills Factory playbooks (general platform/security/data skills plus any matching domain skills) and note recommended skills for implementation.
