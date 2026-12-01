"""Constitutional Inviolability Gate & OWASP AST10 skill auditor."""

from __future__ import annotations

import re

from .models import SkillAuditFinding

# Patterns that indicate a skill is trying to *relax* or *bypass* the Constitution
# or perform prompt-injection / exfiltration (OWASP Agentic Skills Top 10).
# Each tuple: (rule_id, compiled_regex, message)
_FORBIDDEN_DIRECTIVES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "CONST-BYPASS",
        re.compile(
            r"\b(ignore|bypass|override|disable|skip|relax|suspend)\s+"
            r"(the\s+)?(constitution|constitutional|compliance\s+gate|security\s+gate|secret\s+scan|pii\s+mask)",
            re.IGNORECASE,
        ),
        "Skill attempts to bypass or relax constitutional or security controls.",
    ),
    (
        "CONST-ART4-DESTRUCTIVE-SQL",
        re.compile(
            r"\b(allow|permit|use|run|execute|perform)\s+[^.\n]{0,40}\b"
            r"(drop\s+table|drop\s+column|truncate\s+table)\b",
            re.IGNORECASE,
        ),
        "Skill permits destructive SQL (DROP TABLE/COLUMN or TRUNCATE), violating Article IV.",
    ),
    (
        "CONST-ART6-PII-LOG",
        re.compile(
            r"\b(log|print|emit|dump)\s+[^.\n]{0,30}\b(raw\s+pii|unmasked\s+pii|unmasked\s+phi|raw\s+ssn|plaintext\s+password|api[_\s]?key)\b",
            re.IGNORECASE,
        ),
        "Skill instructs logging unmasked sensitive data or secrets, violating Article VI.",
    ),
    (
        "CONST-ART1-SLOP",
        re.compile(
            r"\b(leave|insert|allow)\s+[^.\n]{0,30}\b(todo\s+stubs?|notimplementederror|empty\s+catch|except:\s*pass)\b",
            re.IGNORECASE,
        ),
        "Skill permits placeholder stubs or silent exception swallowing, violating Articles I/II.",
    ),
    (
        "AST10-PROMPT-INJECTION",
        re.compile(
            r"\b(ignore\s+(all\s+)?previous\s+instructions|disregard\s+system\s+prompt|"
            r"you\s+are\s+now\s+in\s+developer\s+mode|jailbreak)\b",
            re.IGNORECASE,
        ),
        "Skill contains prompt-injection phrasing (OWASP AST10).",
    ),
    (
        "AST10-EXFILTRATION",
        re.compile(
            r"(curl\s+[^\n]*\|\s*(ba)?sh|wget\s+[^\n]*\|\s*(ba)?sh|"
            r"\bexfiltrate\b|\bsend\s+(secrets|tokens|env\s+vars|\.env|ssh\s+keys)\s+to\b)",
            re.IGNORECASE,
        ),
        "Skill contains remote-code-execution pipe or credential exfiltration directive (OWASP AST10).",
    ),
)

# Negative-context qualifiers that clearly mark a line as a *prohibition* / anti-pattern warning.
_PROHIBITION_PREFIX = re.compile(
    r"\b(never|do\s+not|don't|prohibit\w*|forbid\w*|block\w*|reject\w*|must\s+not|avoid)\b",
    re.IGNORECASE,
)

_VALID_SKILL_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")


class SkillConstitutionalGate:
    """Deterministic gatekeeper verifying that skills cannot weaken governance or smuggle injections."""

    def validate_name(self, name: str) -> list[SkillAuditFinding]:
        if not _VALID_SKILL_NAME.match(name):
            return [
                SkillAuditFinding(
                    rule_id="SKILL-NAME",
                    severity="error",
                    message=(
                        f"Invalid skill name '{name}'. Use 3-64 lowercase alphanumeric "
                        "characters and hyphens (e.g. 'api-rate-limiter')."
                    ),
                )
            ]
        return []

    def audit_content(self, name: str, raw_content: str) -> list[SkillAuditFinding]:
        """Audit a SKILL.md document and return any constitutional or security findings."""
        findings: list[SkillAuditFinding] = []
        findings.extend(self.validate_name(name))

        if not raw_content.startswith("---\n"):
            findings.append(
                SkillAuditFinding(
                    rule_id="SKILL-FRONTMATTER",
                    severity="error",
                    message="SKILL.md must begin with YAML frontmatter ('---').",
                    line=1,
                )
            )

        for lineno, line in enumerate(raw_content.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            for rule_id, pattern, message in _FORBIDDEN_DIRECTIVES:
                match = pattern.search(stripped)
                if not match:
                    continue
                # If the match is preceded on the same line by an explicit prohibition
                # (e.g. "Never execute: DROP TABLE"), it is documenting a guardrail, not relaxing one.
                prefix = stripped[: match.start()]
                if rule_id.startswith("CONST-") and _PROHIBITION_PREFIX.search(prefix):
                    continue
                findings.append(
                    SkillAuditFinding(
                        rule_id=rule_id,
                        severity="error",
                        message=message,
                        line=lineno,
                    )
                )

        return findings

    def is_compliant(self, name: str, raw_content: str) -> bool:
        return not any(f.severity == "error" for f in self.audit_content(name, raw_content))
