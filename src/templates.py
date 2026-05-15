from __future__ import annotations

from pathlib import Path

from .models import TARGET_TOOLS
from .utils import PROMPTS_DIR


TOOL_GUIDANCE = {
    "Codex": {
        "focus": "Direct implementation instructions, repo structure awareness, acceptance criteria, tests, no fake features, no unnecessary questions.",
        "prompt_file": "codex_context_pack.md",
    },
    "ChatGPT": {
        "focus": "Reasoning support, planning, explanation, writing, and practical problem-solving.",
        "prompt_file": "chatgpt_context_pack.md",
    },
    "Claude Code": {
        "focus": "Repository-aware implementation with careful file inspection and concise execution notes.",
        "prompt_file": "codex_context_pack.md",
    },
    "Cursor": {
        "focus": "Edit existing codebase, preserve file names, make minimal necessary changes, explain changed files.",
        "prompt_file": "cursor_context_pack.md",
    },
    "Base44": {
        "focus": "Web app/product builder, UI/UX requirements, data model, feature flows, visual style, no payment/export dependency.",
        "prompt_file": "base44_context_pack.md",
    },
    "Generic AI Agent": {
        "focus": "Task-focused, context-aware, concise execution instructions.",
        "prompt_file": "build_context_pack.md",
    },
}


def list_prompt_files() -> list[Path]:
    return sorted(PROMPTS_DIR.glob("*.md"))


def load_prompt_templates() -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in list_prompt_files()}


def target_tools() -> list[str]:
    return list(TARGET_TOOLS)


def tool_guidance(tool: str) -> str:
    return TOOL_GUIDANCE.get(tool, TOOL_GUIDANCE["Generic AI Agent"])["focus"]

