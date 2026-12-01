"""Manage, eject, diff, sync, and reset editable core workflow prompts and setups."""

from __future__ import annotations

import difflib
import shutil
from dataclasses import dataclass
from pathlib import Path

from .._assets import _locate_bundled_workflow, _locate_core_pack, _repo_root
from ..presets._manager import PresetManager
from ..presets._resolver import PresetResolver

CORE_COMMANDS: tuple[str, ...] = (
    "constitution",
    "specify",
    "clarify",
    "plan",
    "tasks",
    "checklist",
    "analyze",
    "implement",
    "converge",
)


class PromptError(Exception):
    """Raised when a prompt or workflow setup operation cannot be completed."""


@dataclass(frozen=True)
class PromptEntry:
    """Metadata for a single editable command prompt or workflow setup."""

    name: str
    short_name: str
    kind: str  # "command" | "workflow"
    source: str  # "override" | "preset:<id>" | "core" | "project" | "bundled"
    path: Path | None
    is_overridden: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "short_name": self.short_name,
            "kind": self.kind,
            "source": self.source,
            "path": str(self.path) if self.path is not None else None,
            "is_overridden": self.is_overridden,
        }


def _normalize_command_name(name: str) -> tuple[str, str]:
    """Return ``(canonical_name, short_name)`` for a core command name.

    Accepts ``"specify"``, ``"speckit.specify"``, or ``"speckit-specify"``.
    """
    cleaned = name.strip().lower()
    if cleaned.startswith("speckit."):
        short = cleaned.removeprefix("speckit.")
    elif cleaned.startswith("speckit-"):
        short = cleaned.removeprefix("speckit-")
    else:
        short = cleaned
    if short not in CORE_COMMANDS:
        raise PromptError(
            f"Unknown core prompt '{name}'. Valid prompts: {', '.join(CORE_COMMANDS)} "
            "(or 'workflow:<id>' for workflow setups)."
        )
    return f"speckit.{short}", short


def _is_workflow_target(name: str) -> bool:
    return name.strip().lower().startswith("workflow:")


def _extract_workflow_id(name: str) -> str:
    wf_id = name.strip().lower().removeprefix("workflow:").strip()
    if not wf_id:
        raise PromptError("Workflow target must include an ID, e.g. 'workflow:enterprise'.")
    return wf_id


class PromptManager:
    """Inspect, eject, diff, sync, and reset core workflow prompts and workflow setups."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.resolver = PresetResolver(project_root)
        self.preset_manager = PresetManager(project_root)
        self.overrides_dir = project_root / ".specify" / "templates" / "overrides"
        self.workflows_dir = project_root / ".specify" / "workflows"

    # ------------------------------------------------------------------
    # Discovery & Inspection
    # ------------------------------------------------------------------

    def _core_command_path(self, short_name: str) -> Path | None:
        core_pack = _locate_core_pack()
        if core_pack is not None:
            candidate = core_pack / "commands" / f"{short_name}.md"
            if candidate.is_file():
                return candidate
        candidate = _repo_root() / "templates" / "commands" / f"{short_name}.md"
        if candidate.is_file():
            return candidate
        return None

    def _override_command_path(self, canonical_name: str) -> Path:
        return self.overrides_dir / f"{canonical_name}.md"

    def _command_entry(self, short_name: str) -> PromptEntry:
        canonical = f"speckit.{short_name}"
        override_path = self._override_command_path(canonical)
        if override_path.is_file():
            return PromptEntry(
                name=canonical,
                short_name=short_name,
                kind="command",
                source="override",
                path=override_path,
                is_overridden=True,
            )

        resolved_path, source = self.resolver.resolve_with_source(
            canonical, template_type="command"
        )
        if resolved_path is not None:
            return PromptEntry(
                name=canonical,
                short_name=short_name,
                kind="command",
                source=source or "core",
                path=resolved_path,
                is_overridden=False,
            )

        core_path = self._core_command_path(short_name)
        return PromptEntry(
            name=canonical,
            short_name=short_name,
            kind="command",
            source="core",
            path=core_path,
            is_overridden=False,
        )

    def _discover_workflow_ids(self) -> list[str]:
        seen: set[str] = set()
        ids: list[str] = []

        if self.workflows_dir.is_dir():
            for child in sorted(self.workflows_dir.iterdir()):
                if child.is_dir() and (child / "workflow.yml").is_file():
                    seen.add(child.name)
                    ids.append(child.name)

        for base in (_locate_core_pack(), _repo_root()):
            if base is None:
                continue
            wf_root = base / "workflows"
            if wf_root.is_dir():
                for child in sorted(wf_root.iterdir()):
                    if child.is_dir() and (child / "workflow.yml").is_file() and child.name not in seen:
                        seen.add(child.name)
                        ids.append(child.name)
        return ids

    def _workflow_entry(self, wf_id: str) -> PromptEntry:
        local_file = self.workflows_dir / wf_id / "workflow.yml"
        if local_file.is_file():
            return PromptEntry(
                name=f"workflow:{wf_id}",
                short_name=wf_id,
                kind="workflow",
                source="override",
                path=local_file,
                is_overridden=True,
            )
        bundled_dir = _locate_bundled_workflow(wf_id)
        if bundled_dir is not None and (bundled_dir / "workflow.yml").is_file():
            return PromptEntry(
                name=f"workflow:{wf_id}",
                short_name=wf_id,
                kind="workflow",
                source="bundled",
                path=bundled_dir / "workflow.yml",
                is_overridden=False,
            )
        raise PromptError(f"Workflow '{wf_id}' not found in project or bundled workflows.")

    def list_prompts(self) -> list[PromptEntry]:
        """List all core command prompts and available workflow setups."""
        entries = [self._command_entry(short) for short in CORE_COMMANDS]
        for wf_id in self._discover_workflow_ids():
            entries.append(self._workflow_entry(wf_id))
        return entries

    def _baseline_command_content(self, canonical: str, short: str) -> str:
        """Resolve the composed command content *excluding* any local override."""
        override_path = self._override_command_path(canonical)
        backup: str | None = None
        if override_path.is_file():
            backup = override_path.read_text(encoding="utf-8")
            override_path.unlink()
        try:
            content = self.resolver.resolve_content(canonical, template_type="command")
            if content is not None:
                return content
            core_path = self._core_command_path(short)
            if core_path is not None:
                return core_path.read_text(encoding="utf-8")
            raise PromptError(f"Could not resolve baseline content for '{canonical}'.")
        finally:
            if backup is not None:
                override_path.parent.mkdir(parents=True, exist_ok=True)
                override_path.write_text(backup, encoding="utf-8")

    def show(self, name: str) -> tuple[PromptEntry, str]:
        """Return ``(entry, effective_content)`` for a command prompt or workflow."""
        if _is_workflow_target(name):
            wf_id = _extract_workflow_id(name)
            entry = self._workflow_entry(wf_id)
            assert entry.path is not None
            return entry, entry.path.read_text(encoding="utf-8")

        canonical, short = _normalize_command_name(name)
        entry = self._command_entry(short)
        content = self.resolver.resolve_content(canonical, template_type="command")
        if content is None:
            core_path = self._core_command_path(short)
            if core_path is None:
                raise PromptError(f"Prompt '{canonical}' could not be resolved.")
            content = core_path.read_text(encoding="utf-8")
        return entry, content

    # ------------------------------------------------------------------
    # Eject / Edit / Diff / Reset / Sync
    # ------------------------------------------------------------------

    def eject(self, name: str, *, force: bool = False) -> Path:
        """Copy an effective prompt or workflow YAML into the project's editable override path."""
        if _is_workflow_target(name):
            wf_id = _extract_workflow_id(name)
            dest = self.workflows_dir / wf_id / "workflow.yml"
            if dest.exists() and not force:
                raise PromptError(
                    f"Workflow override already exists at {dest}. Use --force to overwrite."
                )
            bundled_dir = _locate_bundled_workflow(wf_id)
            if bundled_dir is None or not (bundled_dir / "workflow.yml").is_file():
                raise PromptError(f"Bundled workflow '{wf_id}' not found.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bundled_dir / "workflow.yml", dest)
            return dest

        canonical, _ = _normalize_command_name(name)
        dest = self._override_command_path(canonical)
        if dest.exists() and not force:
            raise PromptError(
                f"Prompt override already exists at {dest}. Use --force to overwrite."
            )
        _, content = self.show(canonical)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        return dest

    def eject_all(self, *, force: bool = False) -> list[Path]:
        """Eject all core command prompts into `.specify/templates/overrides/`."""
        ejected: list[Path] = []
        for short in CORE_COMMANDS:
            canonical = f"speckit.{short}"
            dest = self._override_command_path(canonical)
            if dest.exists() and not force:
                continue
            ejected.append(self.eject(canonical, force=force))
        return ejected

    def diff(self, name: str) -> str:
        """Return a unified diff between the local override and its preset/core baseline."""
        if _is_workflow_target(name):
            wf_id = _extract_workflow_id(name)
            local_file = self.workflows_dir / wf_id / "workflow.yml"
            if not local_file.is_file():
                return ""
            bundled_dir = _locate_bundled_workflow(wf_id)
            if bundled_dir is None or not (bundled_dir / "workflow.yml").is_file():
                raise PromptError(f"No bundled baseline found for workflow '{wf_id}'.")
            baseline = (bundled_dir / "workflow.yml").read_text(encoding="utf-8").splitlines(keepends=True)
            current = local_file.read_text(encoding="utf-8").splitlines(keepends=True)
            return "".join(
                difflib.unified_diff(
                    baseline,
                    current,
                    fromfile=f"bundled/{wf_id}/workflow.yml",
                    tofile=f".specify/workflows/{wf_id}/workflow.yml",
                )
            )

        canonical, short = _normalize_command_name(name)
        override_path = self._override_command_path(canonical)
        if not override_path.is_file():
            return ""
        baseline = self._baseline_command_content(canonical, short).splitlines(keepends=True)
        current = override_path.read_text(encoding="utf-8").splitlines(keepends=True)
        return "".join(
            difflib.unified_diff(
                baseline,
                current,
                fromfile=f"baseline/{canonical}.md",
                tofile=f".specify/templates/overrides/{canonical}.md",
            )
        )

    def reset(self, name: str) -> bool:
        """Remove a local override and re-sync the command to restore the baseline."""
        if _is_workflow_target(name):
            wf_id = _extract_workflow_id(name)
            local_file = self.workflows_dir / wf_id / "workflow.yml"
            if not local_file.is_file():
                return False
            local_file.unlink()
            return True

        canonical, _ = _normalize_command_name(name)
        override_path = self._override_command_path(canonical)
        if not override_path.is_file():
            return False
        override_path.unlink()
        self.sync([canonical])
        return True

    def _write_ide_skill_file(self, skill_file: Path, short: str, content: str) -> None:
        """Update an existing materialized IDE SKILL.md while preserving its skill name frontmatter."""
        if content.startswith("---\n") and len(content.split("---\n", 2)) == 3:
            _, fm_raw, body = content.split("---\n", 2)
            if f"name: speckit-{short}" not in fm_raw:
                fm_raw = f"name: speckit-{short}\n{fm_raw.strip()}\n"
            rendered = f"---\n{fm_raw.strip()}\n---\n{body}"
        else:
            rendered = f"---\nname: speckit-{short}\n---\n\n{content}"
        skill_file.write_text(rendered, encoding="utf-8")

    def sync(self, names: list[str] | None = None) -> list[str]:
        """Re-materialize core command prompts into active IDE integrations (Copilot/Claude/etc.)."""
        if names:
            pairs = [_normalize_command_name(n) for n in names]
        else:
            pairs = [(f"speckit.{short}", short) for short in CORE_COMMANDS]
        cmd_names = [canonical for canonical, _ in pairs]

        # 1. Run Spec Kit's native reconciliation for preset-managed commands/skills
        self.preset_manager._reconcile_composed_commands(cmd_names)
        self.preset_manager._reconcile_skills(cmd_names)

        # 2. Also refresh any materialized Copilot/Claude skill or command files directly
        #    so local overrides work even when no preset has been installed yet.
        for canonical, short in pairs:
            _, content = self.show(canonical)
            for rel_skill in (
                Path(".github") / "skills" / f"speckit-{short}" / "SKILL.md",
                Path(".claude") / "skills" / f"speckit-{short}" / "SKILL.md",
            ):
                target = self.project_root / rel_skill
                if target.is_file():
                    self._write_ide_skill_file(target, short, content)
            for rel_cmd in (
                Path(".claude") / "commands" / f"speckit.{short}.md",
                Path(".github") / "prompts" / f"speckit.{short}.prompt.md",
            ):
                target = self.project_root / rel_cmd
                if target.is_file():
                    target.write_text(content, encoding="utf-8")

        return cmd_names
