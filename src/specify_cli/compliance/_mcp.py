"""MCP tool registration for the Compliance subsystem."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from .gatekeeper import ConstitutionGatekeeper
from .signer import AuditSigner


def register(server: MCPServer, *, launch_directory: Path) -> None:
    """Register Compliance Gatekeeper MCP tools on the Spec Kit MCP server."""

    @server.tool(
        name="specify_compliance_audit_plan",
        description="Deterministically audit plan.md against the Enterprise Constitution.",
    )
    def specify_compliance_audit_plan(plan_path: str = "plan.md") -> dict[str, Any]:
        gate = ConstitutionGatekeeper(launch_directory)
        target = Path(plan_path)
        if not target.is_absolute():
            target = launch_directory / target
        return gate.audit_plan(target).to_dict()

    @server.tool(
        name="specify_compliance_review",
        description="Audit git diff added lines against the Enterprise Constitution (anti-slop, SQL, secrets, PII).",
    )
    def specify_compliance_review(staged: bool = False, base: str | None = None) -> dict[str, Any]:
        gate = ConstitutionGatekeeper(launch_directory)
        return gate.review_git_diff(staged=staged, base=base).to_dict()

    @server.tool(
        name="specify_compliance_verify",
        description="Run full workspace compliance verification and optionally sign COMPLIANCE_RECEIPT.json.",
    )
    def specify_compliance_verify(
        sign: bool = False,
        require_backstage: bool | None = None,
    ) -> dict[str, Any]:
        gate = ConstitutionGatekeeper(launch_directory)
        report = gate.audit_workspace(require_backstage=require_backstage)
        payload = report.to_dict()
        if sign:
            signer = AuditSigner(launch_directory)
            receipt = signer.write_receipt(report)
            payload["receipt_path"] = str(receipt)
        return payload
