"""Tests for the durable, hash-chained workflow event log (`specify event-log ...`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specify_cli import app
from specify_cli.event_log import DurableEventLog, redact_sensitive
from specify_cli.mcp_server.server import create_server
from specify_cli.workflows.engine import WorkflowDefinition, WorkflowEngine

runner = CliRunner()


def _make_project(tmp_path: Path) -> Path:
    proj = tmp_path / "svc"
    (proj / ".specify").mkdir(parents=True)
    return proj


def test_event_log_hash_chain_positional_slicing_and_tamper_detection(tmp_path: Path):
    proj = _make_project(tmp_path)
    store = DurableEventLog(proj)

    r1 = store.emit("workflow.started", {"workflow_id": "enterprise"}, run_id="run-001", actor="workflow")
    r2 = store.emit("step.completed", {"step_id": "specify"}, run_id="run-001", actor="workflow")
    r3 = store.emit("workflow.completed", {"status": "completed"}, run_id="run-001", actor="workflow")

    assert (r1.seq, r2.seq, r3.seq) == (1, 2, 3)
    assert r2.prev_hash == r1.event_hash
    assert r3.prev_hash == r2.event_hash

    # Positional slicing
    after_one = store.get_events(after_seq=1, limit=1)
    assert len(after_one) == 1
    assert after_one[0].seq == 2

    # Integrity check passes
    report = store.verify_integrity()
    assert report.valid is True
    assert report.total_events == 3
    assert report.last_seq == 3

    # Tampering with a persisted line must fail hash chain verification
    lines = store.log_path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[1])
    tampered["payload"]["step_id"] = "tampered-step"
    lines[1] = json.dumps(tampered)
    store.log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    bad_report = store.verify_integrity()
    assert bad_report.valid is False
    assert any("payload tampered" in err for err in bad_report.errors)


def test_event_log_redacts_secrets_and_pii_before_writing(tmp_path: Path):
    proj = _make_project(tmp_path)
    store = DurableEventLog(proj)

    rec = store.emit(
        "step.completed",
        {
            "output": "aws=AKIA1234567890ABCDEF ssn=123-45-6789 token=supersecrettoken",
            "password": "my-secret-password",
            "nested": {"api_key": "sk-live-99999"},
        },
        run_id="run-sec",
    )

    raw_disk = store.log_path.read_text(encoding="utf-8")
    assert "AKIA1234567890ABCDEF" not in raw_disk
    assert "123-45-6789" not in raw_disk
    assert "my-secret-password" not in raw_disk
    assert "sk-live-99999" not in raw_disk
    assert "[REDACTED:AWS_KEY]" in rec.payload["output"]
    assert "[REDACTED:SSN]" in rec.payload["output"]
    assert rec.payload["password"] == "[REDACTED]"
    assert rec.payload["nested"]["api_key"] == "[REDACTED]"

    # Direct helper check for private keys
    redacted_key = redact_sensitive("-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----")
    assert redacted_key == "[REDACTED:PRIVATE_KEY]"


def test_workflow_engine_execution_mirrors_to_durable_event_log(tmp_path: Path):
    proj = _make_project(tmp_path)
    wf_def = WorkflowDefinition.from_string(
        """
schema_version: "1.0"
workflow:
  id: "demo-durable"
  name: "Demo Durable Workflow"
  version: "1.0.0"
steps:
  - id: step-one
    type: shell
    run: "echo hello-durable"
"""
    )

    engine = WorkflowEngine(proj)
    state = engine.execute(wf_def)

    store = DurableEventLog(proj)
    assert store.verify_integrity().valid is True

    replay = store.replay_run(state.run_id)
    assert replay.workflow_id == "demo-durable"
    assert replay.status == "completed"
    assert replay.event_count >= 2

    runs = store.list_runs()
    assert any(r["run_id"] == state.run_id and r["status"] == "completed" for r in runs)


def test_event_log_cli_and_compliance_auto_emit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    proj = _make_project(tmp_path)
    monkeypatch.setenv("SPECIFY_INIT_DIR", str(proj))

    # Emit via CLI
    res_emit = runner.invoke(
        app,
        ["event-log", "emit", "gate.approved", "--run-id", "run-42", "--data", '{"approver": "alice"}', "--json"],
    )
    assert res_emit.exit_code == 0, res_emit.output
    emitted = json.loads(res_emit.output)
    assert emitted["seq"] == 1
    assert emitted["event_type"] == "gate.approved"

    # Compliance verify automatically emits compliance.verified
    res_comp = runner.invoke(app, ["compliance", "verify", "--json"])
    assert res_comp.exit_code == 0, res_comp.output

    # List & verify via CLI
    res_list = runner.invoke(app, ["event-log", "list", "--json"])
    assert res_list.exit_code == 0, res_list.output
    listed = json.loads(res_list.output)
    assert [e["event_type"] for e in listed] == ["gate.approved", "compliance.verified"]

    res_verify = runner.invoke(app, ["event-log", "verify", "--json"])
    assert res_verify.exit_code == 0, res_verify.output
    assert json.loads(res_verify.output)["valid"] is True

    # Replay via CLI
    res_replay = runner.invoke(app, ["event-log", "replay", "run-42", "--json"])
    assert res_replay.exit_code == 0, res_replay.output
    assert json.loads(res_replay.output)["event_count"] == 1


def test_event_log_mcp_tools_registered(tmp_path: Path):
    proj = _make_project(tmp_path)
    server = create_server(launch_directory=proj)
    tool_names = set(server._tool_manager._tools.keys())
    assert "specify_event_log_list" in tool_names
    assert "specify_event_log_replay" in tool_names
    assert "specify_event_log_verify" in tool_names
    assert "specify_event_log_emit" in tool_names
