"""CLI subcommands for the Skills Factory (`specify skill ...`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.table import Table

from .._console import console, err_console
from .manager import (
    SkillConstitutionViolationError,
    SkillsFactoryError,
    SkillsFactoryManager,
)


def _get_project_root() -> Path:
    from .. import _require_specify_project

    return _require_specify_project()


def _find_default_spec(project_root: Path) -> Path | None:
    """Locate the most relevant spec.md in the workspace."""
    root_spec = project_root / "spec.md"
    if root_spec.is_file():
        return root_spec
    specs_dir = project_root / "specs"
    if specs_dir.is_dir():
        candidates = sorted(specs_dir.glob("*/spec.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if candidates:
            return candidates[0]
    return None


def register(app: typer.Typer) -> None:
    """Register the `specify skill` subcommand group on the root Typer app."""
    skill_app = typer.Typer(
        name="skill",
        help="Governed Skills Factory: list, inspect, author, route, sync, and audit SKILL.md playbooks",
        add_completion=False,
    )
    app.add_typer(skill_app, name="skill")

    @skill_app.command("list")
    def skill_list(
        domain: str | None = typer.Option(
            None, "--domain", "-d", help="Filter by domain (enterprise, insurance, or all)."
        ),
        category: str | None = typer.Option(None, "--category", "-c", help="Filter by category."),
        source: str | None = typer.Option(None, "--source", help="Filter by source (bundled or project)."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """List available bundled and project-local skills."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)
        items = mgr.list_skills(domain=domain, category=category, source=source)

        if json_output:
            print(json.dumps([i.to_dict() for i in items], indent=2))
            return

        table = Table(title=f"Skills Factory ({len(items)} skills)")
        table.add_column("Name", style="cyan")
        table.add_column("Domain", style="green")
        table.add_column("Category", style="magenta")
        table.add_column("Source", style="dim")
        table.add_column("Description")

        for item in items:
            desc = item.description if len(item.description) <= 72 else item.description[:69] + "..."
            table.add_row(item.name, item.domain, item.category, item.source, desc)
        console.print(table)

    @skill_app.command("get")
    def skill_get(
        name: str = typer.Argument(..., help="Skill name (e.g. expand-contract-db-migrator)."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Inspect a skill's metadata and full markdown instructions."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)
        try:
            doc = mgr.get_skill(name)
        except SkillsFactoryError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc

        if json_output:
            payload = doc.metadata.to_dict()
            payload["body"] = doc.body
            print(json.dumps(payload, indent=2))
            return
        console.print(doc.raw, markup=False)

    @skill_app.command("add")
    def skill_add(
        name: str = typer.Argument(..., help="Lowercase kebab-case skill name."),
        description: str = typer.Option(
            "Custom project engineering skill.", "--description", "-D", help="Short skill description."
        ),
        domain: str = typer.Option("enterprise", "--domain", "-d", help="Domain tag (enterprise, insurance, custom)."),
        category: str = typer.Option("custom", "--category", "-c", help="Category tag."),
        from_file: Annotated[
            Path | None,
            typer.Option("--from", help="Import an existing SKILL.md file instead of scaffolding."),
        ] = None,
        overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite an existing project skill."),
    ) -> None:
        """Add or import a project-local skill (enforces Constitutional Inviolability Gate)."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)
        try:
            if from_file is not None:
                dest = mgr.import_skill_file(name=name, source_file=from_file, overwrite=overwrite)
            else:
                starter_body = (
                    f"# {name.replace('-', ' ').title()} Skill\n\n"
                    "## Purpose\n\n"
                    f"{description}\n\n"
                    "## Guardrails\n\n"
                    "- Follow the project Constitution.\n"
                    "- Enforce deterministic verification and Essential Test Triad coverage.\n"
                )
                dest = mgr.add_skill(
                    name=name,
                    description=description,
                    body=starter_body,
                    domain=domain,
                    category=category,
                    overwrite=overwrite,
                )
        except (SkillConstitutionViolationError, SkillsFactoryError) as exc:
            err_console.print(f"[red]Blocked:[/red] {exc}")
            raise typer.Exit(1) from exc

        console.print(f"[green]Added skill[/green] '{name}' -> {dest.relative_to(root)}")

    @skill_app.command("remove")
    def skill_remove(
        name: str = typer.Argument(..., help="Project skill name to remove."),
    ) -> None:
        """Remove a project-local skill and its materialized IDE copies."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)
        if mgr.remove_skill(name):
            console.print(f"[green]Removed skill[/green] '{name}'.")
        else:
            console.print(f"[dim]No project-local skill named '{name}' was found.[/dim]")

    @skill_app.command("route")
    def skill_route(
        spec_path: Annotated[
            Path | None,
            typer.Argument(help="Path to spec.md (auto-detects root spec.md or latest specs/*/spec.md)."),
        ] = None,
        text: str | None = typer.Option(None, "--text", "-t", help="Route directly from an inline requirement string."),
        domain: str | None = typer.Option(
            None, "--domain", "-d", help="Optional domain filter (enterprise, insurance, all)."
        ),
        top_k: int = typer.Option(5, "--top", "-k", help="Maximum number of skills to recommend."),
        sync: bool = typer.Option(False, "--sync", help="Immediately sync recommended skills to IDE."),
        integration: str = typer.Option("auto", "--integration", "-i", help="IDE target when --sync is used."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Recommend relevant skills from a spec or requirement description."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)

        if text is not None:
            input_text = text
        else:
            target_spec = spec_path if spec_path is not None else _find_default_spec(root)
            if target_spec is None or not target_spec.is_file():
                err_console.print(
                    "[red]Error:[/red] No spec.md found. Pass a file path or --text '...'."
                )
                raise typer.Exit(1)
            input_text = target_spec.read_text(encoding="utf-8")

        matches = mgr.route_skills(input_text, top_k=top_k, domain=domain)

        if sync and matches:
            mgr.sync_skills([m.skill.name for m in matches], integration=integration)

        if json_output:
            print(json.dumps([m.to_dict() for m in matches], indent=2))
            return

        if not matches:
            console.print("[dim]No matching skills met the routing threshold.[/dim]")
            return

        table = Table(title="Routed Skills")
        table.add_column("Skill", style="cyan")
        table.add_column("Domain", style="green")
        table.add_column("Score", justify="right")
        table.add_column("Matched Signals", style="dim")
        for m in matches:
            table.add_row(m.skill.name, m.skill.domain, f"{m.score:.2f}", ", ".join(m.matched_terms))
        console.print(table)

    @skill_app.command("sync")
    def skill_sync(
        skills: Annotated[
            list[str] | None,
            typer.Option("--skill", "-s", help="Specific skill name(s) to sync (repeatable)."),
        ] = None,
        domain: str | None = typer.Option(
            None, "--domain", "-d", help="Sync all skills in a domain (enterprise, insurance, all)."
        ),
        integration: str = typer.Option(
            "auto", "--integration", "-i", help="Target IDE: auto, copilot, claude, or all."
        ),
    ) -> None:
        """Materialize selected skills into .github/skills/ and/or .claude/skills/."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)

        if skills:
            names = list(skills)
        elif domain:
            names = [m.name for m in mgr.list_skills(domain=domain)]
        else:
            names = [m.name for m in mgr.list_skills(source="project")]
            if not names:
                err_console.print(
                    "[red]Error:[/red] Specify --skill <name> or --domain <enterprise|insurance|all>."
                )
                raise typer.Exit(1)

        try:
            written = mgr.sync_skills(names, integration=integration)
        except (SkillConstitutionViolationError, SkillsFactoryError) as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc

        console.print(f"[green]Synced {len(written)} skill file(s)[/green] for integration '{integration}'.")

    @skill_app.command("audit")
    def skill_audit(
        include_bundled: bool = typer.Option(
            False, "--include-bundled", help="Also audit bundled Skills Factory playbooks."
        ),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Audit skills against the Constitutional Inviolability Gate & OWASP AST10 rules."""
        root = _get_project_root()
        mgr = SkillsFactoryManager(root)
        findings_map = mgr.audit_skills(include_bundled=include_bundled)

        if json_output:
            payload = {
                name: [f.to_dict() for f in findings]
                for name, findings in findings_map.items()
            }
            print(json.dumps({"passed": not findings_map, "findings": payload}, indent=2))
            if findings_map:
                raise typer.Exit(1)
            return

        if not findings_map:
            console.print("[green]PASS:[/green] All audited skills comply with the Constitutional Gate.")
            return

        for name, findings in findings_map.items():
            err_console.print(f"[red]FAIL:[/red] Skill '{name}':")
            for f in findings:
                loc = f" (line {f.line})" if f.line else ""
                err_console.print(f"  - [{f.rule_id}]{loc}: {f.message}")
        raise typer.Exit(1)
