#!/usr/bin/env python3
"""Deterministic brownfield repository analyzer (zero external dependencies)."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".specify",
}

_EXT_LANG = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".java": "Java",
    ".kt": "Kotlin",
    ".go": "Go",
    ".rs": "Rust",
    ".cs": "C#",
    ".sql": "SQL",
    ".cbl": "COBOL",
    ".cob": "COBOL",
    ".cpy": "COBOL Copybook",
}

_SENSITIVE_HINT = re.compile(r"\b(ssn|social_security|dob|credit_card|phi|pii|password|secret)\b", re.IGNORECASE)


def analyze(root: Path) -> dict[str, object]:
    lang_counts: Counter[str] = Counter()
    entry_points: list[str] = []
    sensitive_files: list[str] = []

    for path in sorted(root.rglob("*")):
        if any(part in _SKIP_DIRS for part in path.parts) or not path.is_file():
            continue
        rel = str(path.relative_to(root))
        lang = _EXT_LANG.get(path.suffix.lower())
        if lang:
            lang_counts[lang] += 1
        if path.name in {"main.py", "app.py", "server.py", "index.ts", "index.js", "main.go", "Main.java", "Program.cs"}:
            entry_points.append(rel)
        if lang and len(sensitive_files) < 50:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                if _SENSITIVE_HINT.search(text):
                    sensitive_files.append(rel)
            except OSError:
                pass

    return {
        "root": str(root),
        "languages": dict(lang_counts.most_common()),
        "entry_points": entry_points,
        "has_backstage_catalog": (root / "catalog-info.yaml").is_file(),
        "has_mkdocs": (root / "mkdocs.yml").is_file(),
        "sensitive_data_surfaces": sensitive_files,
    }


def main() -> None:
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    print(json.dumps(analyze(target), indent=2))


if __name__ == "__main__":
    main()
