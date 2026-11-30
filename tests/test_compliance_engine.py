"""Tests for the Deterministic Compliance Engine (Gatekeeper, DiffReviewer, AuditSigner, MCP)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.compliance import AuditSigner, ConstitutionGatekeeper
from specify_cli.mcp_server.server import create_server

runner = CliRunner()


def _make_project(tmp_path: Path) -> Path:
    proj = tmp_path / "service"
    (proj / ".specify" / "memory").mkdir(parents=True)
    (proj / ".specify" / "memory" / "constitution.md").write_text("# Constitution\n", encoding="utf-8")
    return proj


def test_audit_plan_happy_path_and_failures(tmp_path: Path):
    proj = _make_project(tmp_path)
    gate = ConstitutionGatekeeper(proj)

    good_plan = proj / "plan.md"
    good_plan.write_text("# Plan\n\n## Constitution Check\n- Expand-Contract verified.\n", encoding="utf-8")
    assert gate.audit_plan(good_plan).passed is True

    bad_plan = proj / "bad_plan.md"
    bad_plan.write_text("# Plan\n\nRun DROP TABLE users; during rollout.\n", encoding="utf-8")
    report = gate.audit_plan(bad_plan)
    assert report.passed is False
    rules = {f.rule_id for f in report.findings}
    assert "ART9-MISSING-CONSTITUTION-CHECK" in rules
    assert "ART4-DROP-TABLE" in rules


@pytest.mark.parametrize(
    "snippet,expected_rule",
    [
        ("# TODO: finish implementation later", "ART1-TODO-STUB"),
        ("raise NotImplementedError()", "ART1-NOT-IMPLEMENTED"),
        ("except Exception: pass", "ART2-EMPTY-EXCEPT"),
        ("ALTER TABLE orders DROP COLUMN legacy_id;", "ART4-DROP-TABLE"),
        ("TRUNCATE TABLE audit_log;", "ART4-TRUNCATE"),
        ("DELETE FROM sessions;", "ART4-UNBOUNDED-DELETE"),
        ("localStorage.setItem('user_profile', data)", "ART5-CLIENT-SILO"),
        ("key = 'AKIA1234567890ABCDEF'", "ART6-AWS-KEY"),
        ("password = 'supersecretpassword123'", "ART6-HARDCODED-SECRET"),
        ("logger.info(f'User ssn={ssn}')", "ART6-UNMASKED-PII-LOG"),
    ],
)
def test_code_rules_detect_all_constitutional_violations(tmp_path: Path, snippet: str, expected_rule: str):
    proj = _make_project(tmp_path)
    gate = ConstitutionGatekeeper(proj)
    findings = gate.audit_text(snippet, path="src/app.py")
    assert any(f.rule_id == expected_rule for f in findings), f"Expected {expected_rule} in {findings}"


def test_unified_diff_only_scans_added_lines(tmp_path: Path):
    proj = _make_project(tmp_path)
    gate = ConstitutionGatekeeper(proj)
    diff = (
        "diff --git a/src/app.py b/src/app.py\n"
        "--- a/src/app.py\n"
        "+++ b/src/app.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-# TODO: old removed slop\n"
        "+def clean_handler():\n"
        "+    return {'status': 'ok'}\n"
    )
    report = gate.audit_unified_diff(diff)
    assert report.passed is True
    assert report.findings == []


def test_audit_signer_creates_and_verifies_hmac_receipt(tmp_path: Path):
    proj = _make_project(tmp_path)
    (proj / "src").mkdir()
    (proj / "src" / "clean.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    (proj / "catalog-info.yaml").write_text("apiVersion: backstage.io/v1alpha1\nkind: Component\n", encoding="utf-8")
    (proj / "mkdocs.yml").write_text("site_name: demo\n", encoding="utf-8")

    gate = ConstitutionGatekeeper(proj)
    report = gate.audit_workspace(require_backstage=True)
    assert report.passed is True

    signer = AuditSigner(proj, secret_key="enterprise-test-hmac-key")
    receipt_path = signer.write_receipt(report)
    assert receipt_path.is_file()
    assert signer.verify_receipt(receipt_path) is True

    # Tampering with the receipt must invalidate the signature
    tampered = json.loads(receipt_path.read_text(encoding="utf-8"))
    tampered["payload"]["passed"] = False
    receipt_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert signer.verify_receipt(receipt_path) is False


def test_compliance_cli_verify_and_install_hooks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    proj = _make_project(tmp_path)
    subprocess.run(["git", "init"], cwd=proj, check=True, capture_output=True)
    monkeypatch.setenv("SPECIFY_INIT_DIR", str(proj))

    res_hook = runner.invoke(app, ["compliance", "install-hooks"])
    assert res_hook.exit_code == 0, res_hook.output
    hook_file = proj / ".git" / "hooks" / "pre-commit"
    assert hook_file.is_file()
    assert "specify compliance review --staged" in hook_file.read_text(encoding="utf-8")

    res_verify = runner.invoke(app, ["compliance", "verify", "--sign", "--json"])
    assert res_verify.exit_code == 0, res_verify.output
    data = json.loads(res_verify.output)
    assert data["passed"] is True
    assert (proj / "COMPLIANCE_RECEIPT.json").is_file()


def test_compliance_mcp_tools_registered(tmp_path: Path):
    proj = _make_project(tmp_path)
    server = create_server(launch_directory=proj)
    tool_names = set(server._tool_manager._tools.keys())
    assert "specify_compliance_audit_plan" in tool_names
    assert "specify_compliance_review" in tool_names
    assert "specify_compliance_verify" in tool_names
