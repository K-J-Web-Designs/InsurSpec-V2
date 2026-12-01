"""CLI subcommands for the durable workflow event log (`specify event-log ...`)."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.table import Table

from .._console import console, err_console
from .store import DurableEventLog


def _get_project_root() -> Path:
    from .. import _require_specify_project

    return _require_specify_project()


def register(app: typer.Typer) -> None:
    """Register the `specify event-log` subcommand group on the root Typer app."""
    log_app = typer.Typer(
        name="event-log",
        help="Durable append-only, hash-chained workflow and governance event log",
        add_completion=False,
    )
    app.add_typer(log_app, name="event-log")

    @log_app.command("list")
    def event_log_list(
        run_id: str | None = typer.Option(None, "--run-id", "-r", help="Filter by workflow run ID."),
        event_type: str | None = typer.Option(None, "--type", "-t", help="Filter by event type."),
        after_seq: int = typer.Option(0, "--after-seq", help="Return only events with seq > N."),
        limit: int | None = typer.Option(50, "--limit", "-n", help="Maximum number of events to return."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """List durable events with positional slicing and filters."""
        root = _get_project_root()
        store = DurableEventLog(root)
        events = store.get_events(
            after_seq=after_seq,
            limit=limit,
            run_id=run_id,
            event_type=event_type,
        )

        if json_output:
            print(json.dumps([e.to_dict() for e in events], indent=2))
            return

        if not events:
            console.print("[dim]No durable events recorded.[/dim]")
            return

        table = Table(title=f"Durable Event Log ({len(events)} event(s))")
        table.add_column("Seq", justify="right", style="cyan")
        table.add_column("Timestamp", style="dim")
        table.add_column("Run ID", style="magenta")
        table.add_column("Event Type", style="green")
        table.add_column("Actor")
        table.add_column("Hash", style="dim")

        for e in events:
            table.add_row(
                str(e.seq),
                e.timestamp,
                e.run_id or "-",
                e.event_type,
                e.actor,
                e.event_hash[:12],
            )
        console.print(table)

    @log_app.command("runs")
    def event_log_runs(
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """List workflow runs reconstructed from the durable event log."""
        root = _get_project_root()
        store = DurableEventLog(root)
        runs = store.list_runs()

        if json_output:
            print(json.dumps(runs, indent=2))
            return

        if not runs:
            console.print("[dim]No workflow runs recorded in the durable event log.[/dim]")
            return

        table = Table(title="Recorded Workflow Runs")
        table.add_column("Run ID", style="cyan")
        table.add_column("Workflow", style="magenta")
        table.add_column("Status", style="green")
        table.add_column("Events", justify="right")
        table.add_column("Last Seq", justify="right")
        for r in runs:
            table.add_row(
                r["run_id"],
                r["workflow_id"] or "-",
                r["status"],
                str(r["event_count"]),
                str(r["last_seq"]),
            )
        console.print(table)

    @log_app.command("replay")
    def event_log_replay(
        run_id: str = typer.Argument(..., help="Workflow run ID to reconstruct from raw events."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Deterministically reconstruct a workflow run's state and timeline from raw events."""
        root = _get_project_root()
        store = DurableEventLog(root)
        summary = store.replay_run(run_id)

        if json_output:
            print(json.dumps(summary.to_dict(), indent=2))
            return

        if summary.event_count == 0:
            err_console.print(f"[red]Not found:[/red] No durable events for run '{run_id}'.")
            raise typer.Exit(1)

        console.print(
            f"[bold]Run:[/bold] {summary.run_id} | [bold]Workflow:[/bold] {summary.workflow_id or '-'} "
            f"| [bold]Status:[/bold] [green]{summary.status}[/green] "
            f"| [bold]Events:[/bold] {summary.event_count} (last seq {summary.last_seq})"
        )
        for item in summary.timeline:
            step_suffix = f" [step={item['step']}]" if item["step"] else ""
            console.print(f"  #{item['seq']} {item['timestamp']} {item['event_type']}{step_suffix}")

    @log_app.command("verify")
    def event_log_verify(
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Verify monotonic sequence numbers and SHA-256 hash chain integrity."""
        root = _get_project_root()
        store = DurableEventLog(root)
        report = store.verify_integrity()

        if json_output:
            print(json.dumps(report.to_dict(), indent=2))
            if not report.valid:
                raise typer.Exit(1)
            return

        if report.valid:
            console.print(
                f"[green]VALID:[/green] Verified {report.total_events} durable event(s) "
                f"(last seq={report.last_seq}, head={report.last_hash[:12]})."
            )
            return

        err_console.print(f"[red]TAMPERED / INVALID:[/red] {len(report.errors)} integrity error(s):")
        for err in report.errors:
            err_console.print(f"  - {err}")
        raise typer.Exit(1)

    @log_app.command("emit")
    def event_log_emit(
        event_type: str = typer.Argument(..., help="Event type name (e.g. gate.approved, spec.created)."),
        run_id: str | None = typer.Option(None, "--run-id", "-r", help="Optional workflow run ID."),
        actor: str = typer.Option("cli", "--actor", "-a", help="Actor label (cli, human, agent)."),
        data: str | None = typer.Option(None, "--data", "-d", help="Optional JSON object payload."),
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """Append a custom durable event (automatically redacts secrets and raw PII)."""
        root = _get_project_root()
        payload: dict[str, object] = {}
        if data:
            try:
                parsed = json.loads(data)
            except json.JSONDecodeError as exc:
                err_console.print(f"[red]Error:[/red] Invalid JSON for --data: {exc}")
                raise typer.Exit(1) from exc
            if not isinstance(parsed, dict):
                err_console.print("[red]Error:[/red] --data must be a JSON object.")
                raise typer.Exit(1)
            payload = parsed

        store = DurableEventLog(root)
        record = store.emit(event_type, payload, run_id=run_id, actor=actor)
        if json_output:
            print(json.dumps(record.to_dict(), indent=2))
            return
        console.print(
            f"[green]Recorded[/green] seq={record.seq} type={record.event_type} hash={record.event_hash[:12]}"
        )
