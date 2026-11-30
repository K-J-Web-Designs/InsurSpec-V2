"""Cryptographic HMAC-SHA256 Compliance Receipt signer and verifier."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .gatekeeper import ComplianceReport

_DEV_FALLBACK_KEY = "specify-local-dev-audit-key"


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


class AuditSigner:
    """Produces and verifies HMAC-SHA256 signed COMPLIANCE_RECEIPT.json artifacts."""

    def __init__(self, project_root: Path, *, secret_key: str | None = None):
        self.project_root = project_root
        env_key = os.environ.get("SPECIFY_AUDIT_SECRET")
        if secret_key is not None:
            self._secret = secret_key
            self._signing_mode = "explicit-hmac"
        elif env_key:
            self._secret = env_key
            self._signing_mode = "enterprise-hmac"
        else:
            self._secret = _DEV_FALLBACK_KEY
            self._signing_mode = "dev-fallback"

    def _compute_signature(self, payload: dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hmac.new(self._secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()

    def _collect_artifact_digests(self) -> dict[str, str | None]:
        candidates = {
            "constitution": self.project_root / ".specify" / "memory" / "constitution.md",
            "spec": self.project_root / "spec.md",
            "plan": self.project_root / "plan.md",
            "tasks": self.project_root / "tasks.md",
            "catalog_info": self.project_root / "catalog-info.yaml",
        }
        return {name: _sha256_file(p) for name, p in candidates.items()}

    def build_receipt(self, report: ComplianceReport) -> dict[str, Any]:
        """Build a signed compliance receipt dictionary from a ComplianceReport."""
        payload: dict[str, Any] = {
            "schema_version": "1.0",
            "generated_at": datetime.now(UTC).isoformat(),
            "signing_mode": self._signing_mode,
            "passed": report.passed,
            "summary": {
                "error_count": sum(1 for f in report.findings if f.severity == "error"),
                "warning_count": sum(1 for f in report.findings if f.severity == "warning"),
                "checked_files_count": len(report.checked_files),
            },
            "artifacts": self._collect_artifact_digests(),
            "findings": [f.to_dict() for f in report.findings],
        }
        signature = self._compute_signature(payload)
        return {
            "payload": payload,
            "algorithm": "HMAC-SHA256",
            "signature": signature,
        }

    def write_receipt(self, report: ComplianceReport, output_path: Path | None = None) -> Path:
        dest = output_path if output_path is not None else self.project_root / "COMPLIANCE_RECEIPT.json"
        receipt = self.build_receipt(report)
        dest.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        return dest

    def verify_receipt(self, receipt_path: Path) -> bool:
        """Return True iff the receipt's HMAC-SHA256 signature matches its payload."""
        if not receipt_path.is_file():
            return False
        try:
            data = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(data, dict) or "payload" not in data or "signature" not in data:
            return False
        expected = self._compute_signature(data["payload"])
        return hmac.compare_digest(str(data["signature"]), expected)
