"""Durable append-only, hash-chained workflow event log with PII/secret redaction."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

_GENESIS_HASH = "0" * 64

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED:AWS_KEY]"),
    (
        re.compile(r"-----BEGIN\s+(?:RSA|EC|OPENSSH|DSA|PGP)?\s*PRIVATE KEY-----[\s\S]*?-----END\s+(?:RSA|EC|OPENSSH|DSA|PGP)?\s*PRIVATE KEY-----"),
        "[REDACTED:PRIVATE_KEY]",
    ),
    (
        re.compile(r"""(?i)\b(password|passwd|api_key|secret_key|access_token|token)\s*([=:])\s*['"]?([^\s'",}]+)"""),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED:SSN]"),
)

_SENSITIVE_KEY_NAMES = frozenset(
    {"password", "passwd", "secret", "api_key", "secret_key", "access_token", "token", "ssn", "social_security", "private_key"}
)


def redact_sensitive(value: Any) -> Any:
    """Recursively redact secrets and raw PII from event payloads before persistence."""
    if isinstance(value, str):
        sanitized = value
        for pattern, replacement in _REDACTION_PATTERNS:
            sanitized = pattern.sub(replacement, sanitized)
        return sanitized
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if key_str.lower() in _SENSITIVE_KEY_NAMES and v is not None:
                out[key_str] = "[REDACTED]"
            else:
                out[key_str] = redact_sensitive(v)
        return out
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return [redact_sensitive(item) for item in value]
    return value


def _compute_event_hash(
    *,
    seq: int,
    timestamp: str,
    run_id: str | None,
    event_type: str,
    actor: str,
    payload: dict[str, Any],
    prev_hash: str,
) -> str:
    canonical_obj = {
        "seq": seq,
        "timestamp": timestamp,
        "run_id": run_id,
        "event_type": event_type,
        "actor": actor,
        "payload": payload,
        "prev_hash": prev_hash,
    }
    raw = json.dumps(canonical_obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8", errors="backslashreplace"
    )
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class EventRecord:
    """Single immutable record in the append-only durable event log."""

    seq: int
    timestamp: str
    run_id: str | None
    event_type: str
    actor: str
    payload: dict[str, Any]
    prev_hash: str
    event_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp": self.timestamp,
            "run_id": self.run_id,
            "event_type": self.event_type,
            "actor": self.actor,
            "payload": self.payload,
            "prev_hash": self.prev_hash,
            "event_hash": self.event_hash,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EventRecord:
        return cls(
            seq=int(data["seq"]),
            timestamp=str(data["timestamp"]),
            run_id=data.get("run_id"),
            event_type=str(data["event_type"]),
            actor=str(data.get("actor", "cli")),
            payload=dict(data.get("payload") or {}),
            prev_hash=str(data["prev_hash"]),
            event_hash=str(data["event_hash"]),
        )


@dataclass(frozen=True)
class IntegrityReport:
    """Result of verifying the SHA-256 hash chain and monotonic sequence of the event log."""

    valid: bool
    total_events: int
    last_seq: int
    last_hash: str
    errors: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "total_events": self.total_events,
            "last_seq": self.last_seq,
            "last_hash": self.last_hash,
            "errors": list(self.errors),
        }


@dataclass(frozen=True)
class RunReplaySummary:
    """Deterministic run state reconstructed strictly from raw append-only events."""

    run_id: str
    workflow_id: str | None
    status: str
    started_at: str | None
    last_event_at: str | None
    event_count: int
    last_seq: int
    steps_completed: tuple[str, ...]
    steps_failed: tuple[str, ...]
    last_step: str | None
    timeline: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "workflow_id": self.workflow_id,
            "status": self.status,
            "started_at": self.started_at,
            "last_event_at": self.last_event_at,
            "event_count": self.event_count,
            "last_seq": self.last_seq,
            "resume_after_seq": self.last_seq,
            "steps_completed": list(self.steps_completed),
            "steps_failed": list(self.steps_failed),
            "last_step": self.last_step,
            "timeline": list(self.timeline),
        }


class DurableEventLog:
    """Thread-safe, append-only, hash-chained JSONL event log at `.specify/events/events.jsonl`."""

    _file_locks: ClassVar[dict[Path, threading.Lock]] = {}
    _locks_guard: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.log_path = (project_root / ".specify" / "events" / "events.jsonl").resolve()

    @classmethod
    def _get_lock(cls, path: Path) -> threading.Lock:
        with cls._locks_guard:
            lock = cls._file_locks.get(path)
            if lock is None:
                lock = threading.Lock()
                cls._file_locks[path] = lock
            return lock

    def _read_tail_state(self) -> tuple[int, str]:
        if not self.log_path.is_file():
            return 0, _GENESIS_HASH
        last_line = ""
        with open(self.log_path, encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if stripped:
                    last_line = stripped
        if not last_line:
            return 0, _GENESIS_HASH
        data = json.loads(last_line)
        return int(data["seq"]), str(data["event_hash"])

    def emit(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        *,
        run_id: str | None = None,
        actor: str = "cli",
    ) -> EventRecord:
        """Append a redacted, hash-chained event record to `.specify/events/events.jsonl`."""
        safe_payload = redact_sensitive(payload or {})
        if not isinstance(safe_payload, dict):
            safe_payload = {"value": safe_payload}

        lock = self._get_lock(self.log_path)
        with lock:
            last_seq, prev_hash = self._read_tail_state()
            seq = last_seq + 1
            ts = datetime.now(UTC).isoformat()
            event_hash = _compute_event_hash(
                seq=seq,
                timestamp=ts,
                run_id=run_id,
                event_type=event_type,
                actor=actor,
                payload=safe_payload,
                prev_hash=prev_hash,
            )
            record = EventRecord(
                seq=seq,
                timestamp=ts,
                run_id=run_id,
                event_type=event_type,
                actor=actor,
                payload=safe_payload,
                prev_hash=prev_hash,
                event_hash=event_hash,
            )
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8", errors="backslashreplace") as f:
                f.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
                f.flush()
            return record

    def get_events(
        self,
        *,
        after_seq: int = 0,
        limit: int | None = None,
        run_id: str | None = None,
        event_type: str | None = None,
    ) -> list[EventRecord]:
        """Read events with positional cursor slicing (`after_seq`, `limit`) and filters."""
        if not self.log_path.is_file():
            return []

        results: list[EventRecord] = []
        with open(self.log_path, encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if not stripped:
                    continue
                rec = EventRecord.from_dict(json.loads(stripped))
                if rec.seq <= after_seq:
                    continue
                if run_id is not None and rec.run_id != run_id:
                    continue
                if event_type is not None and rec.event_type != event_type:
                    continue
                results.append(rec)
                if limit is not None and len(results) >= limit:
                    break
        return results

    def verify_integrity(self) -> IntegrityReport:
        """Verify monotonic sequence numbers and unbroken SHA-256 hash chaining."""
        if not self.log_path.is_file():
            return IntegrityReport(
                valid=True,
                total_events=0,
                last_seq=0,
                last_hash=_GENESIS_HASH,
            )

        errors: list[str] = []
        expected_seq = 1
        expected_prev = _GENESIS_HASH
        count = 0
        last_seq = 0
        last_hash = _GENESIS_HASH

        with open(self.log_path, encoding="utf-8") as f:
            for lineno, line in enumerate(f, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    raw = json.loads(stripped)
                    rec = EventRecord.from_dict(raw)
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                    errors.append(f"Line {lineno}: malformed event JSON ({exc})")
                    continue

                count += 1
                if rec.seq != expected_seq:
                    errors.append(f"Line {lineno}: expected seq={expected_seq}, got seq={rec.seq}")
                if rec.prev_hash != expected_prev:
                    errors.append(
                        f"Line {lineno} (seq={rec.seq}): broken hash chain "
                        f"(expected prev_hash={expected_prev[:12]}..., got {rec.prev_hash[:12]}...)"
                    )
                recomputed = _compute_event_hash(
                    seq=rec.seq,
                    timestamp=rec.timestamp,
                    run_id=rec.run_id,
                    event_type=rec.event_type,
                    actor=rec.actor,
                    payload=rec.payload,
                    prev_hash=rec.prev_hash,
                )
                if rec.event_hash != recomputed:
                    errors.append(
                        f"Line {lineno} (seq={rec.seq}): payload tampered "
                        f"(stored hash {rec.event_hash[:12]}... != computed {recomputed[:12]}...)"
                    )

                expected_seq = rec.seq + 1
                expected_prev = rec.event_hash
                last_seq = rec.seq
                last_hash = rec.event_hash

        return IntegrityReport(
            valid=not errors,
            total_events=count,
            last_seq=last_seq,
            last_hash=last_hash,
            errors=tuple(errors),
        )

    def replay_run(self, run_id: str) -> RunReplaySummary:
        """Reconstruct workflow run state deterministically from raw append-only events."""
        events = self.get_events(run_id=run_id)
        if not events:
            return RunReplaySummary(
                run_id=run_id,
                workflow_id=None,
                status="unknown",
                started_at=None,
                last_event_at=None,
                event_count=0,
                last_seq=0,
                steps_completed=(),
                steps_failed=(),
                last_step=None,
                timeline=(),
            )

        workflow_id: str | None = None
        status = "running"
        steps_completed: list[str] = []
        steps_failed: list[str] = []
        last_step: str | None = None
        timeline: list[dict[str, Any]] = []

        for rec in events:
            p = rec.payload
            if workflow_id is None and isinstance(p.get("workflow_id"), str):
                workflow_id = p["workflow_id"]

            step_id = p.get("step_id") or p.get("step")
            if isinstance(step_id, str):
                last_step = step_id

            et = rec.event_type
            if et in {"workflow.started", "workflow.resumed", "workflow_started", "workflow_resumed"}:
                status = "running"
            elif et in {"workflow.paused", "workflow_interrupted", "gate.paused"}:
                status = "paused"
            elif et in {"workflow.failed", "workflow_failed", "resume_failed"}:
                status = "failed"
            elif et in {"workflow.completed", "workflow_finished"}:
                raw_status = p.get("status")
                status = str(raw_status) if raw_status else "completed"
            elif et in {"step.completed", "step_completed"} and isinstance(step_id, str) and step_id not in steps_completed:
                steps_completed.append(step_id)
            elif et in {"step.failed", "step_failed"} and isinstance(step_id, str) and step_id not in steps_failed:
                steps_failed.append(step_id)

            timeline.append(
                {
                    "seq": rec.seq,
                    "timestamp": rec.timestamp,
                    "event_type": rec.event_type,
                    "actor": rec.actor,
                    "step": step_id,
                }
            )

        return RunReplaySummary(
            run_id=run_id,
            workflow_id=workflow_id,
            status=status,
            started_at=events[0].timestamp,
            last_event_at=events[-1].timestamp,
            event_count=len(events),
            last_seq=events[-1].seq,
            steps_completed=tuple(steps_completed),
            steps_failed=tuple(steps_failed),
            last_step=last_step,
            timeline=tuple(timeline),
        )

    def list_runs(self) -> list[dict[str, Any]]:
        """List distinct run_ids recorded in the event log with reconstructed statuses."""
        seen: list[str] = []
        seen_set: set[str] = set()
        for rec in self.get_events():
            if rec.run_id and rec.run_id not in seen_set:
                seen_set.add(rec.run_id)
                seen.append(rec.run_id)

        out: list[dict[str, Any]] = []
        for rid in seen:
            summary = self.replay_run(rid)
            out.append(
                {
                    "run_id": summary.run_id,
                    "workflow_id": summary.workflow_id,
                    "status": summary.status,
                    "event_count": summary.event_count,
                    "last_seq": summary.last_seq,
                    "started_at": summary.started_at,
                    "last_event_at": summary.last_event_at,
                }
            )
        return out
