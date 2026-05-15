from __future__ import annotations

from collections import defaultdict

from .models import MemoryRecord, ProjectRecord, RawLogRecord


def generate_project_summary(
    project: ProjectRecord,
    memories: list[MemoryRecord],
    raw_logs: list[RawLogRecord] | None = None,
) -> str:
    approved = [memory for memory in memories if memory.status == "approved"]
    grouped: dict[str, list[MemoryRecord]] = defaultdict(list)
    for memory in approved:
        grouped[memory.type].append(memory)

    def top(memory_type: str, count: int = 5) -> list[str]:
        return [
            memory.content
            for memory in sorted(grouped.get(memory_type, []), key=lambda item: item.salience, reverse=True)[:count]
        ]

    lines = [
        f"# {project.name} Summary",
        "",
        "## Project Purpose",
        project.description or "No description recorded yet.",
        "",
        "## Current Goal",
        project.active_goal or "No active goal recorded yet.",
        "",
        "## Current Status",
        project.current_status or "No current status recorded yet.",
        "",
        "## Key Constraints",
        render_items(top("constraint")),
        "",
        "## Important Decisions",
        render_items(top("decision")),
        "",
        "## Known Failures",
        render_items(top("failure") + top("warning")),
        "",
        "## Next Recommended Actions",
        render_items(top("next_action") or infer_next_actions(project, approved)),
        "",
        "## Unresolved Issues",
        render_items(top("edge_case")),
    ]

    if raw_logs:
        lines.extend(["", "## Recent Inputs", render_items([log.title for log in raw_logs[:5]])])
    return "\n".join(lines)


def infer_next_actions(project: ProjectRecord, memories: list[MemoryRecord]) -> list[str]:
    if project.active_goal:
        return [f"Continue toward: {project.active_goal}"]
    if memories:
        return ["Build the next context pack using the highest-salience approved memories."]
    return ["Paste a raw log into Inbox and extract the first durable memories."]


def render_items(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- None recorded."

