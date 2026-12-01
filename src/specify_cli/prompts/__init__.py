"""Editable core workflow prompts and setups for Spec Kit projects."""

from ._commands import register
from ._manager import CORE_COMMANDS, PromptEntry, PromptError, PromptManager

__all__ = [
    "CORE_COMMANDS",
    "PromptEntry",
    "PromptError",
    "PromptManager",
    "register",
]
