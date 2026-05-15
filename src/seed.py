from __future__ import annotations

import sqlite3

from .db import create_memory, create_project, get_project_by_name, list_memories
from .models import MemoryCreate, ProjectCreate


SEED_PROJECTS = [
    ProjectCreate(
        name="Mechnain Walker V1.0",
        description="Portfolio robotics walker project focused on buildable physical mechanisms.",
        active_goal="Produce reliable build instructions and avoid over-complex CAD before proof-of-build.",
        current_status="Active hardware concept and prototyping project.",
        tools_used=["Codex", "Arduino", "CAD", "3D printing"],
        constraints="Prefer physical, buildable designs over simulation-only outputs.",
    ),
    ProjectCreate(
        name="ESP32-CAM Sentinel",
        description="ESP32-CAM monitoring project for practical embedded vision demos.",
        active_goal="Keep the implementation local-first and useful for a portfolio demo.",
        current_status="Concept/project memory seed.",
        tools_used=["ESP32", "Arduino", "Codex"],
    ),
    ProjectCreate(
        name="4WD Rover",
        description="Arduino/ESP32 rover project with PS4 controller style control workflows.",
        active_goal="Preserve known working filenames and controller assumptions.",
        current_status="Active robotics project.",
        tools_used=["Arduino", "ESP32", "Codex"],
    ),
    ProjectCreate(
        name="Portfolio Website",
        description="Mechnain Labs portfolio site for showing buildable AI and robotics projects.",
        active_goal="Prioritize proof-of-build, working demos, and portfolio value.",
        current_status="Active portfolio project area.",
        tools_used=["Streamlit", "Codex", "ChatGPT"],
    ),
    ProjectCreate(
        name="AI Engineering Projects",
        description="Collection of AI-agent, automation, and assessment projects.",
        active_goal="Create clean project structures and Codex-ready prompts.",
        current_status="Ongoing project group.",
        tools_used=["Codex", "ChatGPT", "Cursor", "Base44"],
    ),
]


SEED_MEMORIES = [
    ("preference", "User prefers direct implementation steps.", "global", 9, ["workflow"]),
    ("tool_rule", "User wants original file names preserved.", "global", 9, ["file_names", "codex"]),
    ("project_status", "User builds Mechnain Labs portfolio projects.", "global", 8, ["portfolio"]),
    (
        "inventory",
        "User has Arduino, ESP32, Raspberry Pi 5, 3D printer, sensors, servos, motors, and robotics parts available.",
        "global",
        9,
        ["hardware", "robotics", "inventory"],
    ),
    ("constraint", "User wants projects to be buildable, not simulation-only.", "global", 10, ["hardware", "buildable"]),
    ("preference", "User prefers Codex-ready master prompts.", "global", 8, ["codex", "prompts"]),
    ("preference", "User prefers clear project structures.", "global", 8, ["structure"]),
    ("preference", "User wants outputs that can be used immediately.", "global", 9, ["workflow"]),
    ("warning", "Avoid suggesting paid tools unless clearly optional.", "global", 9, ["paid_tools"]),
    ("warning", "Avoid generic dashboards.", "global", 8, ["product"]),
    ("pattern", "Prioritize proof-of-build, working demos, and portfolio value.", "global", 10, ["portfolio", "demos"]),
    ("tool_rule", "For Codex tasks, include acceptance criteria and run instructions.", "global", 9, ["codex", "tests"]),
    (
        "constraint",
        "For hardware projects, respect current inventory and fabrication limits.",
        "global",
        9,
        ["hardware", "inventory"],
    ),
    (
        "tool_rule",
        "For AI-agent work, preserve previous decisions and avoid repeating failed approaches.",
        "global",
        10,
        ["ai_agents", "decisions"],
    ),
]


def load_seed_data(conn: sqlite3.Connection) -> dict[str, int]:
    created_projects = 0
    for project in SEED_PROJECTS:
        if not get_project_by_name(conn, project.name):
            create_project(conn, project)
            created_projects += 1

    existing_global = {memory.content for memory in list_memories(conn)}
    created_memories = 0
    for memory_type, content, scope, salience, tags in SEED_MEMORIES:
        if content in existing_global:
            continue
        create_memory(
            conn,
            MemoryCreate(
                type=memory_type,
                content=content,
                reason="Seed memory that captures durable user/project preference.",
                source="seed",
                tags=tags,
                salience=salience,
                scope=scope,
                status="approved",
                confidence=0.9,
            ),
        )
        created_memories += 1

    return {"projects": created_projects, "memories": created_memories}

