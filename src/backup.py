from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from .db import (
    create_context_pack,
    create_memory,
    create_project,
    create_raw_log,
    get_project_by_name,
    list_context_packs,
    list_memories,
    list_projects,
    list_raw_logs,
    record_backup,
)
from .models import ContextPackCreate, MemoryCreate, ProjectCreate, RawLogCreate
from .utils import BACKUP_DIR, EXPORT_DIR, DB_PATH, as_iso, json_dumps, slugify, utc_now


def export_all_to_json(conn: sqlite3.Connection, destination: Path | None = None) -> Path:
    destination = destination or EXPORT_DIR / f"{utc_now().strftime('%Y%m%d-%H%M%S')}-full-export.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "exported_at": as_iso(),
        "projects": [project.model_dump(mode="json") for project in list_projects(conn, include_archived=True)],
        "memories": [memory.model_dump(mode="json") for memory in list_memories(conn)],
        "raw_logs": [raw.model_dump(mode="json") for raw in list_raw_logs(conn)],
        "context_packs": [pack.model_dump(mode="json") for pack in list_context_packs(conn)],
    }
    destination.write_text(json_dumps(payload), encoding="utf-8")
    record_backup(conn, "json_export", str(destination), "Full JSON export")
    return destination


def export_memories_to_markdown(conn: sqlite3.Connection, destination: Path | None = None) -> Path:
    destination = destination or EXPORT_DIR / f"{utc_now().strftime('%Y%m%d-%H%M%S')}-approved-memories.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    memories = list_memories(conn, status="approved")
    lines = ["# Approved Memories", ""]
    for memory in memories:
        lines.extend(
            [
                f"## Memory {memory.id}: {memory.type}",
                "",
                f"- Project: {memory.project_name or 'Global'}",
                f"- Scope: {memory.scope}",
                f"- Salience: {memory.salience}",
                f"- Tags: {', '.join(memory.tags) if memory.tags else 'none'}",
                "",
                memory.content,
                "",
                f"Reason: {memory.reason or 'Not recorded.'}",
                "",
            ]
        )
    destination.write_text("\n".join(lines), encoding="utf-8")
    record_backup(conn, "markdown_export", str(destination), "Approved memories Markdown export")
    return destination


def backup_sqlite_database(conn: sqlite3.Connection, destination: Path | None = None) -> Path:
    destination = destination or BACKUP_DIR / f"{utc_now().strftime('%Y%m%d-%H%M%S')}-mechnain-context.sqlite"
    destination.parent.mkdir(parents=True, exist_ok=True)
    conn.commit()
    source_row = conn.execute("PRAGMA database_list").fetchone()
    source = Path(source_row["file"] if source_row else DB_PATH)
    shutil.copy2(source, destination)
    record_backup(conn, "sqlite", str(destination), "SQLite database backup")
    return destination


def restore_from_json(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    wipe_existing: bool = False,
) -> dict[str, int]:
    if wipe_existing:
        conn.execute("DELETE FROM memory_usage")
        conn.execute("DELETE FROM context_packs")
        conn.execute("DELETE FROM memories")
        conn.execute("DELETE FROM raw_logs")
        conn.execute("DELETE FROM projects")
        conn.commit()

    counts = {"projects": 0, "memories": 0, "raw_logs": 0, "context_packs": 0}
    project_id_map: dict[int, int] = {}

    for item in payload.get("projects", []):
        old_id = item.get("id")
        existing = get_project_by_name(conn, item.get("name", ""))
        if existing and not wipe_existing:
            project_id_map[old_id] = existing.id
            continue
        project = create_project(
            conn,
            ProjectCreate(
                name=item["name"],
                description=item.get("description", ""),
                active_goal=item.get("active_goal", ""),
                current_status=item.get("current_status", ""),
                tools_used=item.get("tools_used", []),
                constraints=item.get("constraints", ""),
                archived=item.get("archived", False),
            ),
        )
        if old_id:
            project_id_map[old_id] = project.id
        counts["projects"] += 1

    for item in payload.get("memories", []):
        project_id = project_id_map.get(item.get("project_id"), item.get("project_id"))
        create_memory(
            conn,
            MemoryCreate(
                project_id=project_id,
                project_name=item.get("project_name"),
                type=item.get("type", "pattern"),
                content=item.get("content", ""),
                reason=item.get("reason", ""),
                source=item.get("source", "restore"),
                tags=item.get("tags", []),
                salience=item.get("salience", 5),
                scope=item.get("scope", "project"),
                status=item.get("status", "candidate"),
                confidence=item.get("confidence", 0.7),
                conflict_group=item.get("conflict_group"),
            ),
        )
        counts["memories"] += 1

    for item in payload.get("raw_logs", []):
        create_raw_log(
            conn,
            RawLogCreate(
                project_id=project_id_map.get(item.get("project_id"), item.get("project_id")),
                title=item.get("title", "Restored raw log"),
                content=item.get("content", ""),
                source_type=item.get("source_type", "manual"),
            ),
        )
        counts["raw_logs"] += 1

    for item in payload.get("context_packs", []):
        create_context_pack(
            conn,
            ContextPackCreate(
                project_id=project_id_map.get(item.get("project_id"), item.get("project_id")),
                task=item.get("task", "Restored context pack"),
                target_tool=item.get("target_tool", "Generic AI Agent"),
                desired_output=item.get("desired_output", ""),
                constraints=item.get("constraints", ""),
                generated_content=item.get("generated_content", ""),
                memory_ids_used=[],
                export_path=item.get("export_path"),
            ),
        )
        counts["context_packs"] += 1

    record_backup(conn, "json_restore", "in-app restore", f"Restored counts: {counts}")
    return counts


def load_json_payload(text: str) -> dict[str, Any]:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Backup JSON must contain an object.")
    return data


def export_context_pack(content: str, title: str, suffix: str = "md") -> Path:
    path = EXPORT_DIR / f"{utc_now().strftime('%Y%m%d-%H%M%S')}-{slugify(title)}.{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path

