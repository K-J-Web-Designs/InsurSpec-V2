"""Data models for the Skills Factory subsystem."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SkillMetadata:
    """Parsed YAML frontmatter metadata for a SKILL.md package."""

    name: str
    description: str
    domain: str = "enterprise"  # "enterprise" | "insurance" | custom
    category: str = "general"
    tags: tuple[str, ...] = ()
    source: str = "bundled"  # "bundled" | "project"
    path: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "domain": self.domain,
            "category": self.category,
            "tags": list(self.tags),
            "source": self.source,
            "path": str(self.path) if self.path is not None else None,
        }


@dataclass(frozen=True)
class SkillDocument:
    """Full parsed SKILL.md document (metadata + markdown body)."""

    metadata: SkillMetadata
    body: str
    raw: str


@dataclass(frozen=True)
class SkillAuditFinding:
    """Single deterministic finding from the Constitutional Inviolability Gate."""

    rule_id: str
    severity: str  # "error" | "warning"
    message: str
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "line": self.line,
        }


@dataclass(frozen=True)
class SkillRouteMatch:
    """A ranked skill recommendation produced by SkillRouter."""

    skill: SkillMetadata
    score: float
    matched_terms: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.skill.name,
            "domain": self.skill.domain,
            "category": self.skill.category,
            "description": self.skill.description,
            "score": round(self.score, 2),
            "matched_terms": list(self.matched_terms),
        }
