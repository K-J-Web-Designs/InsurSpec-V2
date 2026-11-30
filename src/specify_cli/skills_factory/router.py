"""Deterministic keyword/domain SkillRouter for lazy-loading relevant skills from specs."""

from __future__ import annotations

import re

from .models import SkillDocument, SkillRouteMatch

# Curated domain/keyword signals to boost precision without requiring an LLM.
_SKILL_KEYWORDS: dict[str, tuple[str, ...]] = {
    # Enterprise / Platform
    "expand-contract-db-migrator": ("migration", "schema", "alter table", "database", "postgres", "ddl", "column", "zero-downtime"),
    "temporal-data-versioning": ("bi-temporal", "bitemporal", "effective_date", "valid_from", "as-of", "historical", "temporal", "point-in-time"),
    "backward-compat-api-guard": ("openapi", "rest", "graphql", "breaking change", "versioning", "backward", "endpoint", "api"),
    "idempotent-event-consumer": ("kafka", "eventbridge", "sqs", "idempotent", "consumer", "outbox", "dedup", "webhook", "queue"),
    "dead-letter-circuit-breaker": ("dlq", "dead-letter", "dead letter", "circuit breaker", "retry", "backoff", "resilience", "poison pill"),
    "saga-orchestration-builder": ("saga", "compensating", "distributed transaction", "orchestration", "rollback", "workflow"),
    "phi-pii-token-masker": ("pii", "phi", "ssn", "hipaa", "redact", "mask", "tokenize", "sensitive", "privacy", "pci"),
    "sox-glba-control-enforcer": ("sox", "glba", "compliance", "financial", "ledger", "dual approval", "control", "regulatory"),
    "static-secret-scanner": ("secret", "credential", "api key", "token", "kms", "vault", "password", "rotation"),
    "audit-trail-lineage": ("audit", "lineage", "immutable", "traceability", "tamper", "provenance", "worm", "log"),
    "adr-architectural-decision": ("adr", "architecture decision", "trade-off", "rfc", "design decision"),
    "backstage-techdocs-cataloger": ("backstage", "catalog-info", "techdocs", "mkdocs", "service catalog", "developer portal"),
    "test-triad-generator": ("pytest", "unit test", "boundary", "triad", "tdd", "test suite", "coverage"),
    "contract-test-pact-author": ("pact", "contract test", "consumer-driven", "provider contract"),
    "sonarqube-quality-gate-pass": ("sonarqube", "sonar", "quality gate", "static analysis", "complexity", "code smell"),
    "mainframe-copybook-parser": ("cobol", "copybook", "ebcdic", "comp-3", "mainframe", "fixed-width"),
    # Insurance Domain
    "fnol-claims-intake": ("fnol", "claim", "claims", "first notice of loss", "adjuster", "loss"),
    "policy-lifecycle-engine": ("policy", "endorsement", "renewal", "cancellation", "bind", "quote", "policyholder"),
    "rating-algorithm-transpiler": ("rating", "premium", "rate table", "tariff", "underwriting", "surcharge", "discount"),
    "actuarial-model-wrapper": ("actuarial", "loss ratio", "reserve", "mortality", "morbidity", "pricing model"),
    "reinsurance-treaty-allocator": ("reinsurance", "treaty", "ceding", "facultative", "quota share", "excess of loss"),
    "insurance-fraud-signal-mesh": ("fraud", "siu", "anomaly", "suspicious", "fraud score"),
    "acord-standard-parser": ("acord", "acord xml", "al3", "accord"),
    "edifact-x12-translator": ("x12", "edi", "834", "835", "837", "270", "271", "edifact"),
    "pas-adapter-generator": ("pas", "guidewire", "policycenter", "claimcenter", "duck creek"),
    "state-filing-doc-synthesizer": ("doi", "naic", "serff", "state filing", "rate filing", "form filing"),
}

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{2,}")


class SkillRouter:
    """Scores candidate skills deterministically against a specification or query."""

    def route(
        self,
        text: str,
        skills: list[SkillDocument],
        *,
        top_k: int = 5,
        domain: str | None = None,
        min_score: float = 1.0,
    ) -> list[SkillRouteMatch]:
        lowered = text.lower()
        text_tokens = set(_TOKEN_RE.findall(lowered))

        matches: list[SkillRouteMatch] = []
        for doc in skills:
            meta = doc.metadata
            if domain and domain != "all" and meta.domain != domain:
                continue

            score = 0.0
            matched: list[str] = []

            # 1. Explicit mention of skill name
            if meta.name in lowered:
                score += 5.0
                matched.append(meta.name)

            # 2. Curated keyword signals
            for kw in _SKILL_KEYWORDS.get(meta.name, ()):
                if kw in lowered:
                    score += 2.0 if " " in kw else 1.5
                    matched.append(kw)

            # 3. Frontmatter tags & category overlap
            for tag in (*meta.tags, meta.category):
                tag_l = tag.lower()
                if len(tag_l) >= 3 and tag_l in text_tokens and tag_l not in matched:
                    score += 1.0
                    matched.append(tag_l)

            # 4. Name-segment overlap (e.g. "migrator", "masker", "parser")
            for seg in meta.name.split("-"):
                if len(seg) >= 4 and seg in text_tokens and seg not in matched:
                    score += 0.75
                    matched.append(seg)

            if score >= min_score:
                matches.append(
                    SkillRouteMatch(
                        skill=meta,
                        score=score,
                        matched_terms=tuple(dict.fromkeys(matched)),
                    )
                )

        matches.sort(key=lambda m: (-m.score, m.skill.name))
        return matches[:top_k]
