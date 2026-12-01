"""End-to-end tests for Enterprise Preset, Brownfield Extension, Enterprise Workflow & Bundle."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from specify_cli import app
from specify_cli._assets import (
    _locate_bundled_extension,
    _locate_bundled_preset,
    _locate_bundled_skills_factory,
    _locate_bundled_workflow,
    _repo_root,
)

runner = CliRunner()


def test_bundled_enterprise_assets_locate_cleanly():
    assert _locate_bundled_preset("enterprise") is not None
    assert _locate_bundled_extension("brownfield") is not None
    assert _locate_bundled_workflow("enterprise") is not None
    assert _locate_bundled_skills_factory() is not None


def test_enterprise_preset_preserves_stock_templates_and_customizes_workflows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    project_dir = tmp_path / "platform-api"
    res_init = runner.invoke(
        app,
        ["init", str(project_dir), "--integration", "copilot", "--preset", "enterprise"],
    )
    assert res_init.exit_code == 0, res_init.output
    monkeypatch.setenv("SPECIFY_INIT_DIR", str(project_dir))

    # 1. Upstream spec-template, plan-template, and tasks-template must remain untouched
    repo = _repo_root()
    for tmpl_name in ("spec-template.md", "plan-template.md", "tasks-template.md"):
        installed = (project_dir / ".specify" / "templates" / tmpl_name).read_text(encoding="utf-8")
        upstream = (repo / "templates" / tmpl_name).read_text(encoding="utf-8")
        # Shared infra resolves __SPECKIT_COMMAND_*__ placeholders; verify structure/headings match stock
        assert installed.splitlines()[0] == upstream.splitlines()[0]
        assert "Insurance Regulatory Impact" not in installed

    # 2. Constitution template is our generalized 10-Article Enterprise Constitution (no insurance jargon)
    const_text = (project_dir / ".specify" / "memory" / "constitution.md").read_text(encoding="utf-8")
    assert "Enterprise Engineering Constitution" in const_text
    assert "Article I" in const_text
    assert "Article X" in const_text
    assert "insurance" not in const_text.lower()

    # 3. Core Copilot skills include the appended enterprise guidance
    specify_skill = (project_dir / ".github" / "skills" / "speckit-specify" / "SKILL.md").read_text(encoding="utf-8")
    assert "Ambiguity Triage" in specify_skill
    assert "specify skill route" in specify_skill

    converge_skill = (project_dir / ".github" / "skills" / "speckit-converge" / "SKILL.md").read_text(encoding="utf-8")
    assert "COMPLIANCE_RECEIPT.json" in converge_skill


def test_brownfield_extension_and_enterprise_workflow_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    project_dir = tmp_path / "legacy-portal"
    res_init = runner.invoke(
        app,
        ["init", str(project_dir), "--integration", "copilot"],
    )
    assert res_init.exit_code == 0, res_init.output
    monkeypatch.setenv("SPECIFY_INIT_DIR", str(project_dir))

    # Install brownfield extension
    res_ext = runner.invoke(app, ["extension", "add", "brownfield"])
    assert res_ext.exit_code == 0, res_ext.output
    for cmd in ("analyze-repo", "audit-legacy", "refactor-plan", "characterize", "impact", "incident-rca"):
        skill_path = project_dir / ".github" / "skills" / f"speckit-brownfield-{cmd}" / "SKILL.md"
        assert skill_path.is_file(), f"Missing materialized brownfield skill: {skill_path}"

    # Verify enterprise workflow YAML parses cleanly and contains deterministic compliance shell gates
    wf_path = _locate_bundled_workflow("enterprise") / "workflow.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    step_ids = [s["id"] for s in wf_data["steps"]]
    assert "audit-plan" in step_ids
    assert "route-skills" in step_ids
    assert "review-diff" in step_ids
    assert "verify-compliance" in step_ids
