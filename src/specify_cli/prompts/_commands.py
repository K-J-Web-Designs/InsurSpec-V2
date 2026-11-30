"""CLI subcommands for inspecting and editing core workflow prompts (`specify prompt ...`)."""

from __future__ import annotations

import json

import typer
from rich.table import Table

from .._console import console, err_console
from ._manager import PromptError, PromptManager


def _get_project_root():
    from .. import _require_specify_project

    return _require_specify_project()


def register(app: typer.Typer) -> None:
    """Register the `specify prompt` subcommand group on the root Typer app."""
    prompt_app = typer.Typer(
        name="prompt",
        help="Inspect, eject, diff, sync, and reset editable core workflow prompts and setups",
        add_completion=False,
    )
    app.add_typer(prompt_app, name="prompt")

    @prompt_app.command("list")
    def prompt_list(
        json_output: bool = typer.Option(False, "--json", help="Emit JSON output."),
    ) -> None:
        """List all core workflow prompts and workflow setups with their active layer."""
        root = _get_project_root()
        mgr = PromptManager(root)
        entries = mgr.list_prompts()

        if json_output:
            print(json.dumps([e.to_dict() for e in entries], indent=2))
            return

        table = Table(title="Editable Workflow Prompts & Setups")
        table.add_column("Name", style="cyan")
        table.add_column("Kind", style="magenta")
        table.add_column("Active Layer", style="green")
        table.add_column("Path", style="dim")

        for entry in entries:
            layer = f"[yellow]{entry.source}[/yellow]" if entry.is_overridden else entry.source
            rel_path = (
                str(entry.path.relative_to(root))
                if entry.path is not None and entry.path.is_relative_to(root)
                else str(entry.path or "-")
            )
            table.add_row(entry.name, entry.kind, layer, rel_path)

        console.print(table)

    @prompt_app.command("show")
    def prompt_show(
        name: str = typer.Argument(..., help="Prompt name (e.g. specify, speckit.plan, workflow:enterprise)."),
    ) -> None:
        """Print the effective composed content of a core workflow prompt or workflow YAML."""
        root = _get_project_root()
        mgr = PromptManager(root)
        try:
            _, content = mgr.show(name)
        except PromptError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc
        console.print(content, markup=False)

    @prompt_app.command("eject")
    def prompt_eject(
        name: str | None = typer.Argument(
            None,
            help="Prompt name (e.g. specify, plan, workflow:enterprise). Omit with --all to eject all core prompts.",
        ),
        all_prompts: bool = typer.Option(False, "--all", help="Eject all core command prompts."),
        force: bool = typer.Option(False, "--force", help="Overwrite existing local override files."),
    ) -> None:
        """Copy core prompt(s) or workflow setup into .specify/ for direct editing."""
        root = _get_project_root()
        mgr = PromptManager(root)
        try:
            if all_prompts:
                paths = mgr.eject_all(force=force)
                console.print(f"[green]Ejected {len(paths)} prompt(s)[/green] into .specify/templates/overrides/")
                for p in paths:
                    console.print(f"  - {p.relative_to(root)}")
                console.print("[dim]Run 'specify prompt sync' after editing to update your IDE slash commands/skills.[/dim]")
                return

            if not name:
                err_console.print("[red]Error:[/red] Provide a prompt name or pass --all.")
                raise typer.Exit(1)

            dest = mgr.eject(name, force=force)
            console.print(f"[green]Ejected[/green] {name} -> {dest.relative_to(root)}")
            console.print("[dim]Edit the file, then run 'specify prompt sync' to update Copilot/Claude.[/dim]")
        except PromptError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc

    @prompt_app.command("diff")
    def prompt_diff(
        name: str = typer.Argument(..., help="Prompt or workflow name to diff against its baseline."),
    ) -> None:
        """Show a unified diff between your edited local override and the preset/core baseline."""
        root = _get_project_root()
        mgr = PromptManager(root)
        try:
            patch = mgr.diff(name)
        except PromptError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc
        if not patch:
            console.print(f"[dim]No local override differences for '{name}'.[/dim]")
            return
        console.print(patch, markup=False)

    @prompt_app.command("sync")
    def prompt_sync(
        name: str | None = typer.Argument(None, help="Optional single prompt name to sync (defaults to all)."),
    ) -> None:
        """Re-materialize edited prompts into active IDE integrations (Copilot/Claude/etc.)."""
        root = _get_project_root()
        mgr = PromptManager(root)
        try:
            synced = mgr.sync([name] if name else None)
        except PromptError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc
        console.print(f"[green]Synced {len(synced)} workflow prompt(s)[/green] to active IDE integration(s).")

    @prompt_app.command("reset")
    def prompt_reset(
        name: str = typer.Argument(..., help="Prompt or workflow name whose local override should be removed."),
    ) -> None:
        """Remove a local prompt/workflow override and restore the preset/core baseline."""
        root = _get_project_root()
        mgr = PromptManager(root)
        try:
            removed = mgr.reset(name)
        except PromptError as exc:
            err_console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1) from exc
        if removed:
            console.print(f"[green]Reset[/green] '{name}' to baseline and re-synced.")
        else:
            console.print(f"[dim]No local override existed for '{name}'.[/dim]")
