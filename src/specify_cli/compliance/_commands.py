"""CLI subcommands for deterministic compliance gates (`specify compliance ...`)."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Annotated

import typer

from .._console import console, err_console
from .gatekeeper import ComplianceReport, ConstitutionGatekeeper
from .signer import AuditSigner

_PRE_COMMIT_HOOK = """#!/usr/bin/env sh
# Managed by Spec Kit (specify compliance install-hooks)
set -e
specify compliance review --staged
specify skill audit
"""


def _get_project_root() -> Path:
    from .. import _require_specify_project

    return _require_specify_project()


def _find_default_plan(project_root: Path) -> Path | None:
    root_plan = project_root / "plan.md"
    if root_plan.is_file():
        return root_plan
    specs_dir = project_root / "specs"
    if specs_dir.is_dir():
        candidates = sorted(specs_dir.glob("*/plan.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if candidates:
            return candidates[0]
    return None


def _render_report(report: ComplianceReport, *, json_output: bool) -> None:
    if json_output:
        print(json.dumps(report.to_dict(), indent=2))
        return
    if report.passed and not report.findings:
        console.print(
            f"[green]PASS:[/green] Compliance check succeeded ({len(report.checked_files)} file(s) checked)."
        )
        return
    for f in report.findings:
        loc = f"{f.path}:{f.line}" if f.path and f.line else (f.path or "")
        loc_prefix = f" ({loc})" if loc else ""
        color = "red" if f.severity == "error" else "yellow"
        console.print(f"[{color}]{f.severity.upper()}[/{color}] [{f.article} / {f.rule_id}]{loc_prefix}: {f.message}")


def register(app: typer.Typer) -> None:
    """Register the `specify compliance` subcommand group on the root Typer app."""
    comp_app = typer.Typer(
        name="compliance",
        help="Deterministic Constitution Gatekeeper, diff reviewer, git hooks, and HMAC receipt signer",
        add_completion=False,
    )
    app.add_typer(comp_app, name="compliance")

    @comp_app.command("audit-plan")
    def compliance_audit_plan(
        plan_path: Annotated[
            Path | None,
            typer.Argument(help="Path to plan.md (auto-detects root plan.md or latest specs/*/plan.md)."),
        ] = None,
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Audit plan.md for Constitution Check compliance and prohibited patterns."""
        root = _get_project_root()
        target = plan_path if plan_path is not None else _find_default_plan(root)
        if target is None:
            err_console.print("[red]Error:[/red] No plan.md found. Pass a path explicitly.")
            raise typer.Exit(1)

        gate = ConstitutionGatekeeper(root)
        report = gate.audit_plan(target)
        _render_report(report, json_output=json_output)
        if not report.passed:
            raise typer.Exit(1)

    @comp_app.command("review")
    def compliance_review(
        staged: bool = typer.Option(False, "--staged", help="Audit staged git diff (--cached)."),
        base: str | None = typer.Option(None, "--base", help="Audit diff against base branch (e.g. main)."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Audit git diff added lines against the 10-Article Constitution."""
        root = _get_project_root()
        gate = ConstitutionGatekeeper(root)
        report = gate.review_git_diff(staged=staged, base=base)
        _render_report(report, json_output=json_output)
        if not report.passed:
            raise typer.Exit(1)

    @comp_app.command("verify")
    def compliance_verify(
        sign: bool = typer.Option(False, "--sign", help="Emit HMAC-SHA256 signed COMPLIANCE_RECEIPT.json."),
        require_backstage: bool | None = typer.Option(
            None, "--require-backstage/--no-require-backstage", help="Require catalog-info.yaml and mkdocs.yml."
        ),
        out: Annotated[
            Path | None,
            typer.Option("--out", help="Output path for compliance receipt."),
        ] = None,
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Run full workspace compliance verification and optionally emit a signed receipt."""
        root = _get_project_root()
        gate = ConstitutionGatekeeper(root)
        report = gate.audit_workspace(require_backstage=require_backstage)

        receipt_path: Path | None = None
        if sign:
            signer = AuditSigner(root)
            receipt_path = signer.write_receipt(report, output_path=out)

        from ..event_log.store import DurableEventLog

        DurableEventLog(root).emit(
            "compliance.verified",
            {
                "passed": report.passed,
                "signed": sign,
                "receipt_path": str(receipt_path) if receipt_path is not None else None,
                "error_count": sum(1 for f in report.findings if f.severity == "error"),
            },
            actor="cli",
        )

        if json_output:
            payload = report.to_dict()
            if receipt_path is not None:
                payload["receipt_path"] = str(receipt_path)
            print(json.dumps(payload, indent=2))
        else:
            _render_report(report, json_output=False)
            if receipt_path is not None:
                console.print(f"[green]Signed compliance receipt[/green] -> {receipt_path}")

        if not report.passed:
            raise typer.Exit(1)

    @comp_app.command("install-hooks")
    def compliance_install_hooks() -> None:
        """Install a git pre-commit hook running compliance review and skill audit."""
        root = _get_project_root()
        hooks_dir = root / ".git" / "hooks"
        if not hooks_dir.is_dir():
            err_console.print("[red]Error:[/red] No .git/hooks directory found. Initialize git first.")
            raise typer.Exit(1)
        hook_file = hooks_dir / "pre-commit"
        hook_file.write_text(_PRE_COMMIT_HOOK, encoding="utf-8")
        current_mode = hook_file.stat().st_mode
        hook_file.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        console.print(f"[green]Installed pre-commit hook[/green] -> {hook_file.relative_to(root)}")
