"""Deterministic 10-Article Enterprise Constitution Gatekeeper & Diff Reviewer."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Deterministic code/SQL/diff rules mapped to the 10-Article Enterprise Constitution.
_CODE_RULES: tuple[tuple[str, str, re.Pattern[str], str], ...] = (
    # Article I — Anti-Slop Safeguards
    (
        "Article I",
        "ART1-TODO-STUB",
        re.compile(r"(#|//|/\*)\s*(TODO|FIXME|XXX)\b", re.IGNORECASE),
        "Placeholder stub comment (TODO/FIXME) detected.",
    ),
    (
        "Article I",
        "ART1-NOT-IMPLEMENTED",
        re.compile(r"\braise\s+NotImplementedError\b"),
        "Unimplemented stub (NotImplementedError) detected.",
    ),
    (
        "Article I",
        "ART1-TRUNCATION",
        re.compile(r"(//|#)\s*\.\.\.\s*(rest of|remaining|existing)", re.IGNORECASE),
        "Truncated code ellipsis placeholder detected.",
    ),
    # Article II — Architecture & Resilience
    (
        "Article II",
        "ART2-EMPTY-EXCEPT",
        re.compile(r"except(\s+Exception)?\s*:\s*pass\b"),
        "Silent exception swallowing ('except: pass') detected.",
    ),
    (
        "Article II",
        "ART2-EMPTY-CATCH",
        re.compile(r"catch\s*\([^)]*\)\s*\{\s*\}"),
        "Empty catch block detected.",
    ),
    # Article IV — Data Preservation (Expand-Contract)
    (
        "Article IV",
        "ART4-DROP-TABLE",
        re.compile(r"\bDROP\s+(TABLE|COLUMN)\b", re.IGNORECASE),
        "Destructive SQL (DROP TABLE/COLUMN) violates Expand-Contract migration policy.",
    ),
    (
        "Article IV",
        "ART4-TRUNCATE",
        re.compile(r"\bTRUNCATE\s+TABLE\b", re.IGNORECASE),
        "Destructive SQL (TRUNCATE TABLE) is prohibited.",
    ),
    (
        "Article IV",
        "ART4-UNBOUNDED-DELETE",
        re.compile(r"\bDELETE\s+FROM\s+[A-Za-z0-9_.\"`]+\s*;", re.IGNORECASE),
        "Unbounded DELETE FROM without WHERE clause detected.",
    ),
    # Article V — State Consistency
    (
        "Article V",
        "ART5-CLIENT-SILO",
        re.compile(r"localStorage\.setItem\(\s*['\"]user_", re.IGNORECASE),
        "Unsynchronized client-only user state in localStorage detected.",
    ),
    # Article VI — Security, Secrets & Sensitive Data Hygiene
    (
        "Article VI",
        "ART6-AWS-KEY",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "Hardcoded AWS Access Key ID detected.",
    ),
    (
        "Article VI",
        "ART6-PRIVATE-KEY",
        re.compile(r"-----BEGIN\s+(RSA|EC|OPENSSH|DSA|PGP)?\s*PRIVATE KEY-----"),
        "Hardcoded private key block detected.",
    ),
    (
        "Article VI",
        "ART6-HARDCODED-SECRET",
        re.compile(
            r"""\b(password|passwd|api_key|secret_key|access_token)\s*=\s*['"][^'"]{8,}['"]""",
            re.IGNORECASE,
        ),
        "Potential hardcoded credential or secret assignment detected.",
    ),
    (
        "Article VI",
        "ART6-UNMASKED-PII-LOG",
        re.compile(
            r"\b(logger|logging|console)\.(debug|info|warn|warning|error|log)\([^)]*\b(ssn|social_security|credit_card|dob|date_of_birth|raw_phi|raw_pii)\b",
            re.IGNORECASE,
        ),
        "Potential unmasked sensitive data (PII/PHI) written to application logs.",
    ),
)

_SCANNABLE_SUFFIXES = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".java",
        ".kt",
        ".go",
        ".rs",
        ".cs",
        ".sql",
        ".sh",
        ".ps1",
        ".yml",
        ".yaml",
    }
)

_SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
        ".specify",
    }
)


@dataclass(frozen=True)
class ComplianceFinding:
    """Single deterministic compliance finding."""

    article: str
    rule_id: str
    severity: str  # "error" | "warning"
    message: str
    path: str | None = None
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "article": self.article,
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "path": self.path,
            "line": self.line,
        }


@dataclass
class ComplianceReport:
    """Aggregated deterministic compliance audit result."""

    findings: list[ComplianceFinding] = field(default_factory=list)
    checked_files: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not any(f.severity == "error" for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "error_count": sum(1 for f in self.findings if f.severity == "error"),
            "warning_count": sum(1 for f in self.findings if f.severity == "warning"),
            "checked_files_count": len(self.checked_files),
            "findings": [f.to_dict() for f in self.findings],
        }


class ConstitutionGatekeeper:
    """Audits plans, repository files, git diffs, and Backstage metadata deterministically."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.config = self._load_config()

    def _load_config(self) -> dict[str, Any]:
        cfg_path = self.project_root / ".specify" / "compliance.yaml"
        if cfg_path.is_file():
            try:
                loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    return loaded
            except yaml.YAMLError:
                pass
        return {}

    def audit_text(self, text: str, *, path: str | None = None) -> list[ComplianceFinding]:
        """Scan arbitrary text/code line by line against constitutional code rules."""
        findings: list[ComplianceFinding] = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            for article, rule_id, pattern, message in _CODE_RULES:
                if pattern.search(line):
                    findings.append(
                        ComplianceFinding(
                            article=article,
                            rule_id=rule_id,
                            severity="error",
                            message=message,
                            path=path,
                            line=lineno,
                        )
                    )
        return findings

    def audit_plan(self, plan_path: Path) -> ComplianceReport:
        """Audit a plan.md document against Article IV, VI, and IX requirements."""
        report = ComplianceReport(checked_files=[str(plan_path)])
        if not plan_path.is_file():
            report.findings.append(
                ComplianceFinding(
                    article="Article IX",
                    rule_id="ART9-MISSING-PLAN",
                    severity="error",
                    message=f"Plan file not found: {plan_path}",
                    path=str(plan_path),
                )
            )
            return report

        content = plan_path.read_text(encoding="utf-8")
        if "constitution check" not in content.lower():
            report.findings.append(
                ComplianceFinding(
                    article="Article IX",
                    rule_id="ART9-MISSING-CONSTITUTION-CHECK",
                    severity="error",
                    message="plan.md must include a '## Constitution Check' (or '## Mandatory Constitution Check') section.",
                    path=str(plan_path),
                )
            )

        # Check plan for destructive SQL or hardcoded secrets
        for lineno, line in enumerate(content.splitlines(), start=1):
            for article, rule_id, pattern, message in _CODE_RULES:
                if rule_id.startswith(("ART4-", "ART6-")) and pattern.search(line):
                    report.findings.append(
                        ComplianceFinding(
                            article=article,
                            rule_id=rule_id,
                            severity="error",
                            message=message,
                            path=str(plan_path),
                            line=lineno,
                        )
                    )
        return report

    def audit_backstage(self, *, require_backstage: bool | None = None) -> list[ComplianceFinding]:
        """Check Article X service cataloging (`catalog-info.yaml` and `mkdocs.yml`)."""
        enforced = (
            require_backstage
            if require_backstage is not None
            else bool(self.config.get("require_backstage", False))
        )
        severity = "error" if enforced else "warning"
        findings: list[ComplianceFinding] = []

        catalog = self.project_root / "catalog-info.yaml"
        if not catalog.is_file():
            findings.append(
                ComplianceFinding(
                    article="Article X",
                    rule_id="ART10-MISSING-CATALOG",
                    severity=severity,
                    message="Missing Backstage service descriptor 'catalog-info.yaml'.",
                    path="catalog-info.yaml",
                )
            )
        else:
            try:
                data = yaml.safe_load(catalog.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or "apiVersion" not in data or "kind" not in data:
                    findings.append(
                        ComplianceFinding(
                            article="Article X",
                            rule_id="ART10-INVALID-CATALOG",
                            severity="error",
                            message="catalog-info.yaml must define 'apiVersion' and 'kind'.",
                            path="catalog-info.yaml",
                        )
                    )
            except yaml.YAMLError as exc:
                findings.append(
                    ComplianceFinding(
                        article="Article X",
                        rule_id="ART10-INVALID-CATALOG",
                        severity="error",
                        message=f"Invalid YAML in catalog-info.yaml: {exc}",
                        path="catalog-info.yaml",
                    )
                )

        mkdocs = self.project_root / "mkdocs.yml"
        if not mkdocs.is_file():
            findings.append(
                ComplianceFinding(
                    article="Article X",
                    rule_id="ART10-MISSING-MKDOCS",
                    severity=severity,
                    message="Missing Backstage TechDocs config 'mkdocs.yml'.",
                    path="mkdocs.yml",
                )
            )

        return findings

    def audit_workspace(self, *, require_backstage: bool | None = None) -> ComplianceReport:
        """Scan source files across the workspace plus Article X Backstage checks."""
        report = ComplianceReport()

        for path in sorted(self.project_root.rglob("*")):
            if any(part in _SKIP_DIRS for part in path.parts):
                continue
            if not path.is_file() or path.suffix.lower() not in _SCANNABLE_SUFFIXES:
                continue
            # Skip test fixtures that intentionally embed test tokens/patterns
            rel = str(path.relative_to(self.project_root))
            if rel.startswith("tests/") or "/tests/" in rel:
                continue
            report.checked_files.append(rel)
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            report.findings.extend(self.audit_text(content, path=rel))

        report.findings.extend(self.audit_backstage(require_backstage=require_backstage))
        return report

    def review_git_diff(
        self,
        *,
        staged: bool = False,
        base: str | None = None,
    ) -> ComplianceReport:
        """Audit added lines in `git diff` against the Constitution."""
        cmd = ["git", "diff", "--unified=0"]
        if staged:
            cmd.append("--cached")
        elif base:
            cmd.append(f"{base}...HEAD")

        proc = subprocess.run(
            cmd,
            cwd=self.project_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return ComplianceReport(
                findings=[
                    ComplianceFinding(
                        article="Article VI",
                        rule_id="DIFF-GIT-ERROR",
                        severity="error",
                        message=f"git diff failed: {proc.stderr.strip() or 'unknown error'}",
                    )
                ]
            )

        return self.audit_unified_diff(proc.stdout)

    def audit_unified_diff(self, diff_text: str) -> ComplianceReport:
        """Parse a unified diff and scan only newly added lines."""
        report = ComplianceReport()
        current_file: str | None = None
        current_line = 0
        seen_files: set[str] = set()

        for raw_line in diff_text.splitlines():
            if raw_line.startswith("+++ b/"):
                current_file = raw_line[6:].strip()
                if current_file not in seen_files:
                    seen_files.add(current_file)
                    report.checked_files.append(current_file)
                continue
            if raw_line.startswith("@@ "):
                m = re.search(r"\+(\d+)", raw_line)
                current_line = int(m.group(1)) if m else 1
                continue
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                added_code = raw_line[1:]
                for article, rule_id, pattern, message in _CODE_RULES:
                    if pattern.search(added_code):
                        report.findings.append(
                            ComplianceFinding(
                                article=article,
                                rule_id=rule_id,
                                severity="error",
                                message=message,
                                path=current_file,
                                line=current_line,
                            )
                        )
                current_line += 1
        return report
