"""SkillsFactoryManager: CRUD, Constitutional Gate, routing, and IDE skill sync."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from .._assets import _locate_bundled_skills_factory
from .gate import SkillConstitutionalGate
from .models import SkillAuditFinding, SkillDocument, SkillMetadata, SkillRouteMatch
from .router import SkillRouter

_INTEGRATION_SKILL_DIRS: dict[str, Path] = {
    "copilot": Path(".github/skills"),
    "claude": Path(".claude/skills"),
}


class SkillsFactoryError(Exception):
    """Raised when a Skills Factory operation fails."""


class SkillConstitutionViolationError(SkillsFactoryError):
    """Raised when a skill violates the Constitutional Inviolability Gate."""

    def __init__(self, name: str, findings: list[SkillAuditFinding]):
        self.name = name
        self.findings = findings
        details = "; ".join(f"[{f.rule_id}] {f.message}" for f in findings)
        super().__init__(f"Skill '{name}' blocked by Constitutional Gate: {details}")


def parse_skill_file(path: Path, *, source: str) -> SkillDocument:
    """Parse a SKILL.md file into a SkillDocument."""
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---\n"):
        raise SkillsFactoryError(f"Skill file '{path}' is missing YAML frontmatter.")
    parts = raw.split("---\n", 2)
    if len(parts) < 3:
        raise SkillsFactoryError(f"Skill file '{path}' has malformed YAML frontmatter.")
    meta_dict = yaml.safe_load(parts[1]) or {}
    if not isinstance(meta_dict, dict):
        raise SkillsFactoryError(f"Skill frontmatter in '{path}' must be a YAML mapping.")

    name = str(meta_dict.get("name") or path.parent.name).strip()
    description = str(meta_dict.get("description") or "").strip()
    domain = str(meta_dict.get("domain") or "enterprise").strip()
    category = str(meta_dict.get("category") or "general").strip()
    raw_tags = meta_dict.get("tags") or []
    tags = tuple(str(t).strip() for t in raw_tags) if isinstance(raw_tags, list) else ()

    metadata = SkillMetadata(
        name=name,
        description=description,
        domain=domain,
        category=category,
        tags=tags,
        source=source,
        path=path,
    )
    return SkillDocument(metadata=metadata, body=parts[2].lstrip("\n"), raw=raw)


def render_skill_markdown(
    *,
    name: str,
    description: str,
    body: str,
    domain: str = "enterprise",
    category: str = "custom",
    tags: list[str] | None = None,
) -> str:
    """Render a normalized SKILL.md document with YAML frontmatter."""
    meta: dict[str, object] = {
        "name": name,
        "description": description,
        "domain": domain,
        "category": category,
    }
    if tags:
        meta["tags"] = tags
    fm = yaml.safe_dump(meta, sort_keys=False).strip()
    return f"---\n{fm}\n---\n\n{body.strip()}\n"


class SkillsFactoryManager:
    """Manages bundled and project-local skills, routing, auditing, and IDE sync."""

    def __init__(self, project_root: Path, *, bundled_dir: Path | None = None):
        self.project_root = project_root
        self.project_skills_dir = project_root / ".specify" / "skills"
        self.bundled_dir = bundled_dir if bundled_dir is not None else _locate_bundled_skills_factory()
        self.gate = SkillConstitutionalGate()
        self.router = SkillRouter()

    def _load_dir(self, directory: Path | None, *, source: str) -> dict[str, SkillDocument]:
        result: dict[str, SkillDocument] = {}
        if directory is None or not directory.is_dir():
            return result
        for child in sorted(directory.iterdir()):
            skill_file = child / "SKILL.md"
            if child.is_dir() and skill_file.is_file():
                doc = parse_skill_file(skill_file, source=source)
                result[doc.metadata.name] = doc
        return result

    def load_all(self) -> dict[str, SkillDocument]:
        """Load bundled skills overlaid with project-local skills."""
        skills = self._load_dir(self.bundled_dir, source="bundled")
        skills.update(self._load_dir(self.project_skills_dir, source="project"))
        return skills

    def list_skills(
        self,
        *,
        domain: str | None = None,
        category: str | None = None,
        source: str | None = None,
    ) -> list[SkillMetadata]:
        docs = self.load_all().values()
        out: list[SkillMetadata] = []
        for doc in docs:
            m = doc.metadata
            if domain and domain != "all" and m.domain != domain:
                continue
            if category and m.category != category:
                continue
            if source and m.source != source:
                continue
            out.append(m)
        return sorted(out, key=lambda m: (m.domain, m.category, m.name))

    def get_skill(self, name: str) -> SkillDocument:
        skills = self.load_all()
        if name not in skills:
            raise SkillsFactoryError(f"Skill '{name}' not found.")
        return skills[name]

    def add_skill(
        self,
        *,
        name: str,
        description: str,
        body: str,
        domain: str = "enterprise",
        category: str = "custom",
        tags: list[str] | None = None,
        overwrite: bool = False,
    ) -> Path:
        """Create a project-local skill after passing the Constitutional Inviolability Gate."""
        rendered = render_skill_markdown(
            name=name,
            description=description,
            body=body,
            domain=domain,
            category=category,
            tags=tags,
        )
        findings = self.gate.audit_content(name, rendered)
        if any(f.severity == "error" for f in findings):
            raise SkillConstitutionViolationError(name, findings)

        dest = self.project_skills_dir / name / "SKILL.md"
        if dest.exists() and not overwrite:
            raise SkillsFactoryError(
                f"Project skill '{name}' already exists at {dest}. Pass --overwrite to replace."
            )
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rendered, encoding="utf-8")
        return dest

    def import_skill_file(
        self,
        *,
        name: str,
        source_file: Path,
        overwrite: bool = False,
    ) -> Path:
        """Import an existing SKILL.md file into `.specify/skills/<name>/SKILL.md` with Gate check."""
        if not source_file.is_file():
            raise SkillsFactoryError(f"Source file not found: {source_file}")
        raw = source_file.read_text(encoding="utf-8")
        findings = self.gate.audit_content(name, raw)
        if any(f.severity == "error" for f in findings):
            raise SkillConstitutionViolationError(name, findings)

        dest = self.project_skills_dir / name / "SKILL.md"
        if dest.exists() and not overwrite:
            raise SkillsFactoryError(
                f"Project skill '{name}' already exists at {dest}. Pass --overwrite to replace."
            )
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(raw, encoding="utf-8")
        return dest

    def remove_skill(self, name: str) -> bool:
        """Remove a project-local skill and any materialized IDE copies."""
        removed = False
        skill_dir = self.project_skills_dir / name
        if skill_dir.is_dir():
            shutil.rmtree(skill_dir)
            removed = True

        for rel_dir in _INTEGRATION_SKILL_DIRS.values():
            ide_dir = self.project_root / rel_dir / name
            if ide_dir.is_dir():
                shutil.rmtree(ide_dir)
                removed = True
        return removed

    def route_skills(
        self,
        text: str,
        *,
        top_k: int = 5,
        domain: str | None = None,
    ) -> list[SkillRouteMatch]:
        return self.router.route(
            text,
            list(self.load_all().values()),
            top_k=top_k,
            domain=domain,
        )

    def _resolve_target_integrations(self, integration: str) -> list[str]:
        if integration == "all":
            return list(_INTEGRATION_SKILL_DIRS.keys())
        if integration in _INTEGRATION_SKILL_DIRS:
            return [integration]
        if integration != "auto":
            raise SkillsFactoryError(
                f"Unsupported integration '{integration}'. Choose: auto, copilot, claude, all."
            )

        detected: list[str] = []
        if (self.project_root / ".github").is_dir():
            detected.append("copilot")
        if (self.project_root / ".claude").is_dir():
            detected.append("claude")
        return detected or ["copilot"]

    def sync_skills(
        self,
        skill_names: list[str],
        *,
        integration: str = "auto",
    ) -> list[Path]:
        """Materialize selected skills into IDE skill directories for lazy discovery."""
        skills = self.load_all()
        targets = self._resolve_target_integrations(integration)
        written: list[Path] = []

        for name in skill_names:
            if name not in skills:
                raise SkillsFactoryError(f"Cannot sync unknown skill '{name}'.")
            doc = skills[name]
            findings = self.gate.audit_content(name, doc.raw)
            if any(f.severity == "error" for f in findings):
                raise SkillConstitutionViolationError(name, findings)

            for target in targets:
                dest = self.project_root / _INTEGRATION_SKILL_DIRS[target] / name / "SKILL.md"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(doc.raw, encoding="utf-8")
                written.append(dest)

        return written

    def audit_skills(
        self,
        *,
        include_bundled: bool = False,
    ) -> dict[str, list[SkillAuditFinding]]:
        """Audit project-local (and optionally bundled) skills against the Constitutional Gate."""
        results: dict[str, list[SkillAuditFinding]] = {}
        targets = (
            self.load_all()
            if include_bundled
            else self._load_dir(self.project_skills_dir, source="project")
        )
        for name, doc in sorted(targets.items()):
            findings = self.gate.audit_content(name, doc.raw)
            if findings:
                results[name] = findings
        return results
