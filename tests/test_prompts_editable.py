"""Tests for editable core workflow prompts and workflow setups (`specify prompt ...`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.prompts import CORE_COMMANDS, PromptError, PromptManager

runner = CliRunner()


def _init_project(tmp_path: Path, integration: str = "copilot") -> Path:
    project_dir = tmp_path / "demo-service"
    result = runner.invoke(
        app,
        ["init", str(project_dir), "--integration", integration, "--ignore-agent-tools"],
    )
    assert result.exit_code == 0, result.output
    return project_dir


def test_prompt_list_show_eject_diff_sync_reset_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    project_dir = _init_project(tmp_path, integration="copilot")
    monkeypatch.setenv("SPECIFY_INIT_DIR", str(project_dir))

    # 1. List prompts via CLI (--json)
    res_list = runner.invoke(app, ["prompt", "list", "--json"])
    assert res_list.exit_code == 0, res_list.output
    entries = json.loads(res_list.output)
    names = {e["name"] for e in entries}
    for cmd in CORE_COMMANDS:
        assert f"speckit.{cmd}" in names
    assert "workflow:enterprise" in names

    # 2. Eject `specify` prompt into .specify/templates/overrides/
    res_eject = runner.invoke(app, ["prompt", "eject", "specify"])
    assert res_eject.exit_code == 0, res_eject.output
    override_file = project_dir / ".specify" / "templates" / "overrides" / "speckit.specify.md"
    assert override_file.is_file()

    # Duplicate eject without --force should fail cleanly (Expected Failure)
    res_dup = runner.invoke(app, ["prompt", "eject", "specify"])
    assert res_dup.exit_code == 1

    # 3. Edit the ejected prompt and inspect unified diff
    custom_marker = "## Custom Org Guardrail: Always check API latency SLOs"
    override_file.write_text(
        override_file.read_text(encoding="utf-8") + f"\n\n{custom_marker}\n",
        encoding="utf-8",
    )
    res_diff = runner.invoke(app, ["prompt", "diff", "specify"])
    assert res_diff.exit_code == 0, res_diff.output
    assert custom_marker in res_diff.output

    # 4. Sync edited prompt into Copilot skill directory
    res_sync = runner.invoke(app, ["prompt", "sync", "specify"])
    assert res_sync.exit_code == 0, res_sync.output
    copilot_skill = project_dir / ".github" / "skills" / "speckit-specify" / "SKILL.md"
    assert copilot_skill.is_file()
    assert custom_marker in copilot_skill.read_text(encoding="utf-8")

    # 5. Reset removes override and restores baseline
    res_reset = runner.invoke(app, ["prompt", "reset", "specify"])
    assert res_reset.exit_code == 0, res_reset.output
    assert not override_file.exists()
    assert custom_marker not in copilot_skill.read_text(encoding="utf-8")


def test_prompt_eject_and_diff_workflow_setup(tmp_path: Path):
    project_dir = _init_project(tmp_path, integration="claude")
    mgr = PromptManager(project_dir)

    wf_dest = mgr.eject("workflow:enterprise")
    assert wf_dest == project_dir / ".specify" / "workflows" / "enterprise" / "workflow.yml"
    assert wf_dest.is_file()
    assert mgr.diff("workflow:enterprise") == ""

    # Customize workflow YAML
    wf_dest.write_text(wf_dest.read_text(encoding="utf-8") + "\n# Custom step comment\n", encoding="utf-8")
    patch = mgr.diff("workflow:enterprise")
    assert "# Custom step comment" in patch

    assert mgr.reset("workflow:enterprise") is True
    assert not wf_dest.exists()


def test_prompt_unknown_name_raises_error(tmp_path: Path):
    project_dir = _init_project(tmp_path)
    mgr = PromptManager(project_dir)
    with pytest.raises(PromptError):
        mgr.show("does-not-exist")
