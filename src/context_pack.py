from __future__ import annotations

from collections import defaultdict

from .models import GeneratedContextPack, MemoryRecord, ProjectRecord


SECTION_TYPES = {
    "User Preferences": {"preference", "style_rule"},
    "Relevant Constraints": {"constraint"},
    "Decisions Already Made": {"decision", "project_status", "next_action"},
    "Known Failures / Avoid": {"failure", "warning", "edge_case"},
    "Tool Rules": {"tool_rule", "prompt"},
    "Useful Patterns": {"pattern", "procedure"},
    "Relevant Resources": {"resource", "inventory"},
}


def generate_context_pack(
    project: ProjectRecord | None,
    task: str,
    target_tool: str,
    desired_output: str,
    extra_constraints: str = "",
    selected_memories: list[MemoryRecord] | None = None,
) -> GeneratedContextPack:
    memories = selected_memories or []
    grouped = group_memories(memories)
    project_name = project.name if project else "Global / No project selected"
    description = project.description if project else ""
    active_goal = project.active_goal if project else ""
    current_status = project.current_status if project else ""

    lines = [
        "# Context Pack",
        "",
        "## Target Tool",
        target_tool,
        "",
        "## Project",
        project_name,
        "",
        "## Task",
        task,
        "",
        "## Desired Output",
        desired_output or "Complete the task with a useful, directly usable result.",
        "",
        "## User Preferences",
        render_memory_list(grouped["User Preferences"]),
        "",
        "## Project Summary",
        render_project_summary(description, active_goal, current_status),
        "",
        "## Current Goal",
        active_goal or task,
        "",
        "## Relevant Constraints",
        render_memory_list(grouped["Relevant Constraints"], extra=extra_constraints),
        "",
        "## Decisions Already Made",
        render_memory_list(grouped["Decisions Already Made"]),
        "",
        "## Known Failures / Avoid",
        render_memory_list(grouped["Known Failures / Avoid"]),
        "",
        "## Tool Rules",
        render_memory_list(grouped["Tool Rules"]),
        "",
        "## Useful Patterns",
        render_memory_list(grouped["Useful Patterns"]),
        "",
        "## Relevant Resources",
        render_memory_list(grouped["Relevant Resources"]),
        "",
        "## Final Task Prompt",
        build_final_prompt(
            target_tool=target_tool,
            project_name=project_name,
            task=task,
            desired_output=desired_output,
            constraints=collect_constraints(grouped, extra_constraints),
            avoid=grouped["Known Failures / Avoid"],
        ),
        "",
    ]

    return GeneratedContextPack(
        content="\n".join(lines),
        memory_ids_used=[memory.id for memory in memories if memory.id is not None],
        target_tool=target_tool,
        task=task,
    )


def group_memories(memories: list[MemoryRecord]) -> dict[str, list[MemoryRecord]]:
    grouped: dict[str, list[MemoryRecord]] = defaultdict(list)
    for memory in memories:
        for section, types in SECTION_TYPES.items():
            if memory.type in types:
                grouped[section].append(memory)
                break
    return grouped


def render_memory_list(memories: list[MemoryRecord], extra: str = "") -> str:
    lines = []
    if extra.strip():
        lines.append(f"- {extra.strip()}")
    for memory in sorted(memories, key=lambda item: item.salience, reverse=True):
        reason = f" ({memory.reason})" if memory.reason else ""
        lines.append(f"- {memory.content}{reason}")
    return "\n".join(lines) if lines else "- None relevant."


def render_project_summary(description: str, active_goal: str, current_status: str) -> str:
    lines = []
    if description:
        lines.append(f"- Purpose: {description}")
    if active_goal:
        lines.append(f"- Active goal: {active_goal}")
    if current_status:
        lines.append(f"- Current status: {current_status}")
    return "\n".join(lines) if lines else "- No project summary recorded yet."


def collect_constraints(grouped: dict[str, list[MemoryRecord]], extra_constraints: str) -> list[str]:
    constraints = [memory.content for memory in grouped["Relevant Constraints"] + grouped["Tool Rules"]]
    if extra_constraints.strip():
        constraints.insert(0, extra_constraints.strip())
    return constraints


def build_final_prompt(
    target_tool: str,
    project_name: str,
    task: str,
    desired_output: str,
    constraints: list[str],
    avoid: list[MemoryRecord],
) -> str:
    constraints_block = "\n".join(f"- {item}" for item in constraints) if constraints else "- Use the context above."
    avoid_block = "\n".join(f"- {memory.content}" for memory in avoid) if avoid else "- Do not repeat known failed approaches."
    output = desired_output or "A complete, working answer."

    if target_tool == "Codex":
        return "\n".join(
            [
                "You are Codex acting as a senior engineer inside the repository.",
                f"Project: {project_name}",
                f"Task: {task}",
                f"Desired output: {output}",
                "",
                "Use the context above before editing.",
                "Implementation requirements:",
                "- Inspect the existing repo before changing files.",
                "- Preserve existing filenames unless explicitly told to rename them.",
                "- Make the smallest complete set of changes that satisfies the task.",
                "- Implement working code, not placeholders.",
                "- Add or update tests where reasonable.",
                "- Include acceptance criteria and run/test instructions.",
                "- Do not ask unnecessary questions.",
                "- Do not create fake features.",
                "",
                "Constraints:",
                constraints_block,
                "",
                "Avoid:",
                avoid_block,
            ]
        )

    if target_tool == "ChatGPT":
        return "\n".join(
            [
                "Use the context above to help solve the task.",
                f"Problem: {task}",
                f"Desired output format: {output}",
                "",
                "Rules:",
                "- Be direct and practical.",
                "- Use the project constraints.",
                "- Avoid previously failed approaches.",
                "- Give the fastest useful path first.",
                "",
                "Constraints:",
                constraints_block,
                "",
                "Avoid:",
                avoid_block,
            ]
        )

    if target_tool == "Cursor":
        return "\n".join(
            [
                "You are Cursor editing an existing codebase.",
                f"Project: {project_name}",
                f"Task: {task}",
                f"Desired output: {output}",
                "",
                "Rules:",
                "- Inspect relevant files first.",
                "- Preserve filenames unless explicitly instructed.",
                "- Avoid broad rewrites when targeted edits are enough.",
                "- Keep changes clean and reviewable.",
                "- Explain changed files and why.",
                "- Ensure the app still runs.",
                "",
                "Constraints:",
                constraints_block,
                "",
                "Avoid:",
                avoid_block,
            ]
        )

    if target_tool == "Base44":
        return "\n".join(
            [
                "You are building or improving a web app in Base44.",
                f"App/project: {project_name}",
                f"Task: {task}",
                f"Desired output: {output}",
                "",
                "Include:",
                "- App purpose and feature flows.",
                "- Real screens and real user actions.",
                "- Useful data structures.",
                "- Professional futuristic visual style without childish decoration.",
                "- No fake metrics unless clearly sample data.",
                "",
                "Constraints:",
                constraints_block,
                "",
                "Avoid:",
                avoid_block,
            ]
        )

    return "\n".join(
        [
            "Use the context above to complete the task well.",
            f"Project: {project_name}",
            f"Task: {task}",
            f"Desired output: {output}",
            "",
            "Constraints:",
            constraints_block,
            "",
            "Avoid:",
            avoid_block,
            "",
            "Return a concise, directly usable result.",
        ]
    )

