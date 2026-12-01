"""MCP tool registration for the durable workflow event log."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from .store import DurableEventLog


def register(server: MCPServer, *, launch_directory: Path) -> None:
    """Register Durable Event Log MCP tools on the Spec Kit MCP server."""

    @server.tool(
        name="specify_event_log_list",
        description="Read durable append-only workflow and governance events with positional cursor slicing.",
    )
    def specify_event_log_list(
        after_seq: int = 0,
        limit: int = 50,
        run_id: str | None = None,
        event_type: str | None = None,
    ) -> dict[str, Any]:
        store = DurableEventLog(launch_directory)
        events = store.get_events(
            after_seq=after_seq,
            limit=limit,
            run_id=run_id,
            event_type=event_type,
        )
        return {"count": len(events), "events": [e.to_dict() for e in events]}

    @server.tool(
        name="specify_event_log_replay",
        description="Deterministically reconstruct a workflow run's status and timeline from raw durable events.",
    )
    def specify_event_log_replay(run_id: str) -> dict[str, Any]:
        store = DurableEventLog(launch_directory)
        return store.replay_run(run_id).to_dict()

    @server.tool(
        name="specify_event_log_verify",
        description="Verify the monotonic sequence and SHA-256 hash chain integrity of the durable event log.",
    )
    def specify_event_log_verify() -> dict[str, Any]:
        store = DurableEventLog(launch_directory)
        return store.verify_integrity().to_dict()

    @server.tool(
        name="specify_event_log_emit",
        description="Append a redacted, hash-chained durable event to `.specify/events/events.jsonl`.",
    )
    def specify_event_log_emit(
        event_type: str,
        payload: dict[str, Any] | None = None,
        run_id: str | None = None,
        actor: str = "agent",
    ) -> dict[str, Any]:
        store = DurableEventLog(launch_directory)
        record = store.emit(event_type, payload or {}, run_id=run_id, actor=actor)
        return record.to_dict()
