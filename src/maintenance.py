from __future__ import annotations

from pathlib import Path

from .models import MemoryRecord
from .prune import (
    detect_conflicts,
    find_duplicates,
    low_salience_archive_suggestions,
    promote_hot_suggestions,
    suggest_stale_memories,
)
from .utils import EXPORT_DIR, utc_now


def generate_weekly_maintenance_report(memories: list[MemoryRecord]) -> str:
    duplicates = find_duplicates(memories, threshold=0.55)
    stale = suggest_stale_memories(memories)
    low = low_salience_archive_suggestions(memories)
    conflicts = detect_conflicts(memories)
    promotions = promote_hot_suggestions(memories)

    lines = [
        "# Weekly Memory Maintenance Report",
        "",
        f"Generated: {utc_now().isoformat()}",
        "",
        "## Summary",
        f"- Total memories reviewed: {len(memories)}",
        f"- Duplicate candidates: {len(duplicates)}",
        f"- Stale suggestions: {len(stale)}",
        f"- Low-salience archive suggestions: {len(low)}",
        f"- Conflict warnings: {len(conflicts)}",
        f"- Hot promotion suggestions: {len(promotions)}",
        "",
        "## Duplicate Candidates",
        render_duplicates(duplicates),
        "",
        "## Conflict Warnings",
        render_conflicts(conflicts),
        "",
        "## Stale Suggestions",
        render_suggestions(stale),
        "",
        "## Low-Salience Archive Suggestions",
        render_suggestions(low),
        "",
        "## Hot Memory Promotion Suggestions",
        render_suggestions(promotions),
        "",
        "## Recommended Weekly Actions",
        "- Merge obvious duplicates.",
        "- Archive memories that are stale, vague, or no longer useful.",
        "- Resolve conflict warnings before using those memories in context packs.",
        "- Promote repeatedly useful high-salience memories to hot scope.",
        "- Paste important outcomes from recent AI-agent runs back into Inbox.",
        "",
    ]
    return "\n".join(lines)


def save_weekly_maintenance_report(
    memories: list[MemoryRecord],
    output_dir: Path = EXPORT_DIR,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{utc_now().strftime('%Y%m%d-%H%M%S')}-weekly-maintenance-report.md"
    path.write_text(generate_weekly_maintenance_report(memories), encoding="utf-8")
    return path


def render_duplicates(duplicates) -> str:
    if not duplicates:
        return "- None detected."
    lines = []
    for item in duplicates:
        lines.append(f"- Memory {item.memory_a.id} and Memory {item.memory_b.id} ({item.ratio:.2f}): {item.reason}")
        lines.append(f"  - A: {item.memory_a.content}")
        lines.append(f"  - B: {item.memory_b.content}")
    return "\n".join(lines)


def render_conflicts(conflicts) -> str:
    if not conflicts:
        return "- None detected."
    lines = []
    for item in conflicts:
        lines.append(f"- Memory {item.memory_a.id} and Memory {item.memory_b.id}: {item.reason}")
        lines.append(f"  - A: {item.memory_a.content}")
        lines.append(f"  - B: {item.memory_b.content}")
    return "\n".join(lines)


def render_suggestions(suggestions) -> str:
    if not suggestions:
        return "- None detected."
    return "\n".join(
        f"- Memory {item.memory.id}: {item.suggested_action}. {item.reason} Content: {item.memory.content}"
        for item in suggestions
    )
