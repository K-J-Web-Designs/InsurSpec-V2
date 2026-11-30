"""MCP tool registration for the Skills Factory subsystem."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from .manager import SkillsFactoryError, SkillsFactoryManager


def register(server: MCPServer, *, launch_directory: Path) -> None:
    """Register Skills Factory MCP tools on the Spec Kit MCP server."""

    @server.tool(
        name="specify_skill_list",
        description="List available bundled and project-local skills, optionally filtered by domain (enterprise/insurance) or category.",
    )
    def specify_skill_list(
        domain: str | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        mgr = SkillsFactoryManager(launch_directory)
        items = mgr.list_skills(domain=domain, category=category)
        return {"count": len(items), "skills": [i.to_dict() for i in items]}

    @server.tool(
        name="specify_skill_get",
        description="Fetch the full SKILL.md metadata and instructions for a skill by name.",
    )
    def specify_skill_get(name: str) -> dict[str, Any]:
        mgr = SkillsFactoryManager(launch_directory)
        try:
            doc = mgr.get_skill(name)
        except SkillsFactoryError as exc:
            return {"error": str(exc)}
        payload = doc.metadata.to_dict()
        payload["body"] = doc.body
        return payload

    @server.tool(
        name="specify_skill_route",
        description="Recommend the most relevant SKILL.md playbooks for a given specification or requirement text.",
    )
    def specify_skill_route(
        text: str,
        top_k: int = 5,
        domain: str | None = None,
    ) -> dict[str, Any]:
        mgr = SkillsFactoryManager(launch_directory)
        matches = mgr.route_skills(text, top_k=top_k, domain=domain)
        return {"count": len(matches), "matches": [m.to_dict() for m in matches]}

    @server.tool(
        name="specify_skill_audit",
        description="Audit project-local (and optionally bundled) skills against the Constitutional Inviolability Gate and OWASP AST10 rules.",
    )
    def specify_skill_audit(include_bundled: bool = False) -> dict[str, Any]:
        mgr = SkillsFactoryManager(launch_directory)
        findings_map = mgr.audit_skills(include_bundled=include_bundled)
        return {
            "passed": not findings_map,
            "findings": {
                name: [f.to_dict() for f in findings]
                for name, findings in findings_map.items()
            },
        }
