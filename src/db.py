from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .models import (
    ContextPackCreate,
    ContextPackRecord,
    MemoryCreate,
    MemoryRecord,
    ProjectCreate,
    ProjectRecord,
    RawLogCreate,
    RawLogRecord,
)
from .utils import DB_PATH, as_iso, ensure_directories, json_dumps, json_loads, tokenize, utc_now


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    ensure_directories()
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL DEFAULT '',
            active_goal TEXT NOT NULL DEFAULT '',
            current_status TEXT NOT NULL DEFAULT '',
            tools_used TEXT NOT NULL DEFAULT '[]',
            constraints TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            project_name TEXT,
            type TEXT NOT NULL,
            content TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT 'manual',
            tags TEXT NOT NULL DEFAULT '[]',
            salience INTEGER NOT NULL DEFAULT 5,
            scope TEXT NOT NULL DEFAULT 'project',
            status TEXT NOT NULL DEFAULT 'candidate',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_used_at TEXT,
            expires_at TEXT,
            use_count INTEGER NOT NULL DEFAULT 0,
            confidence REAL NOT NULL DEFAULT 0.7,
            conflict_group TEXT
        );

        CREATE TABLE IF NOT EXISTS raw_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'manual',
            created_at TEXT NOT NULL,
            processed INTEGER NOT NULL DEFAULT 0,
            extracted_count INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS context_packs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
            task TEXT NOT NULL,
            target_tool TEXT NOT NULL,
            desired_output TEXT NOT NULL DEFAULT '',
            constraints TEXT NOT NULL DEFAULT '',
            generated_content TEXT NOT NULL,
            memory_ids_used TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            export_path TEXT
        );

        CREATE TABLE IF NOT EXISTS memory_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_id INTEGER NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
            context_pack_id INTEGER REFERENCES context_packs(id) ON DELETE SET NULL,
            task TEXT NOT NULL DEFAULT '',
            target_tool TEXT NOT NULL DEFAULT '',
            used_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS prompt_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            target_tool TEXT,
            content TEXT NOT NULL,
            path TEXT,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS maintenance_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_type TEXT NOT NULL,
            summary TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS backups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            path TEXT NOT NULL,
            created_at TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT ''
        );
        """
    )
    initialize_fts(conn)
    conn.commit()


def initialize_fts(conn: sqlite3.Connection) -> None:
    try:
        conn.executescript(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                content,
                reason,
                tags,
                project_name,
                source,
                content='memories',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                INSERT INTO memories_fts(rowid, content, reason, tags, project_name, source)
                VALUES (new.id, new.content, new.reason, new.tags, coalesce(new.project_name, ''), new.source);
            END;

            CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, content, reason, tags, project_name, source)
                VALUES ('delete', old.id, old.content, old.reason, old.tags, coalesce(old.project_name, ''), old.source);
            END;

            CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, content, reason, tags, project_name, source)
                VALUES ('delete', old.id, old.content, old.reason, old.tags, coalesce(old.project_name, ''), old.source);
                INSERT INTO memories_fts(rowid, content, reason, tags, project_name, source)
                VALUES (new.id, new.content, new.reason, new.tags, coalesce(new.project_name, ''), new.source);
            END;
            """
        )
    except sqlite3.OperationalError:
        pass


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = [
        "projects",
        "memories",
        "raw_logs",
        "context_packs",
        "memory_usage",
        "prompt_templates",
        "maintenance_runs",
        "backups",
    ]
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}


def create_project(conn: sqlite3.Connection, data: ProjectCreate | dict[str, Any]) -> ProjectRecord:
    project = data if isinstance(data, ProjectCreate) else ProjectCreate(**data)
    now = as_iso()
    cursor = conn.execute(
        """
        INSERT INTO projects (name, description, active_goal, current_status, tools_used, constraints, created_at, updated_at, archived)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project.name,
            project.description,
            project.active_goal,
            project.current_status,
            json_dumps(project.tools_used),
            project.constraints,
            now,
            now,
            int(project.archived),
        ),
    )
    conn.commit()
    return get_project(conn, cursor.lastrowid)


def update_project(conn: sqlite3.Connection, project_id: int, **fields: Any) -> ProjectRecord:
    allowed = {"name", "description", "active_goal", "current_status", "tools_used", "constraints", "archived"}
    updates = []
    values: list[Any] = []
    for key, value in fields.items():
        if key not in allowed:
            continue
        updates.append(f"{key} = ?")
        values.append(json_dumps(value) if key == "tools_used" else int(value) if key == "archived" else value)
    updates.append("updated_at = ?")
    values.append(as_iso())
    values.append(project_id)
    conn.execute(f"UPDATE projects SET {', '.join(updates)} WHERE id = ?", values)
    conn.commit()
    return get_project(conn, project_id)


def get_project(conn: sqlite3.Connection, project_id: int | None) -> ProjectRecord | None:
    if project_id is None:
        return None
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return project_from_row(row) if row else None


def get_project_by_name(conn: sqlite3.Connection, name: str) -> ProjectRecord | None:
    row = conn.execute("SELECT * FROM projects WHERE name = ?", (name,)).fetchone()
    return project_from_row(row) if row else None


def list_projects(conn: sqlite3.Connection, include_archived: bool = False) -> list[ProjectRecord]:
    sql = "SELECT * FROM projects"
    params: list[Any] = []
    if not include_archived:
        sql += " WHERE archived = 0"
    sql += " ORDER BY archived ASC, updated_at DESC, name ASC"
    return [project_from_row(row) for row in conn.execute(sql, params).fetchall()]


def create_memory(conn: sqlite3.Connection, data: MemoryCreate | dict[str, Any]) -> MemoryRecord:
    memory = data if isinstance(data, MemoryCreate) else MemoryCreate(**data)
    project_name = memory.project_name
    if memory.project_id and not project_name:
        project = get_project(conn, memory.project_id)
        project_name = project.name if project else None
    now = as_iso()
    cursor = conn.execute(
        """
        INSERT INTO memories (
            project_id, project_name, type, content, reason, source, tags, salience, scope, status,
            created_at, updated_at, expires_at, confidence, conflict_group
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            memory.project_id,
            project_name,
            memory.type,
            memory.content,
            memory.reason,
            memory.source,
            json_dumps(memory.tags),
            memory.salience,
            memory.scope,
            memory.status,
            now,
            now,
            memory.expires_at.isoformat() if memory.expires_at else None,
            memory.confidence,
            memory.conflict_group,
        ),
    )
    conn.commit()
    return get_memory(conn, cursor.lastrowid)


def bulk_create_memories(conn: sqlite3.Connection, memories: Iterable[MemoryCreate]) -> list[MemoryRecord]:
    return [create_memory(conn, memory) for memory in memories]


def get_memory(conn: sqlite3.Connection, memory_id: int) -> MemoryRecord | None:
    row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    return memory_from_row(row) if row else None


def update_memory(conn: sqlite3.Connection, memory_id: int, **fields: Any) -> MemoryRecord:
    allowed = {
        "project_id",
        "project_name",
        "type",
        "content",
        "reason",
        "source",
        "tags",
        "salience",
        "scope",
        "status",
        "last_used_at",
        "expires_at",
        "use_count",
        "confidence",
        "conflict_group",
    }
    updates = []
    values: list[Any] = []
    for key, value in fields.items():
        if key not in allowed:
            continue
        updates.append(f"{key} = ?")
        if key == "tags":
            values.append(json_dumps(value))
        elif key in {"last_used_at", "expires_at"} and hasattr(value, "isoformat"):
            values.append(value.isoformat())
        else:
            values.append(value)
    updates.append("updated_at = ?")
    values.append(as_iso())
    values.append(memory_id)
    conn.execute(f"UPDATE memories SET {', '.join(updates)} WHERE id = ?", values)
    conn.commit()
    return get_memory(conn, memory_id)


def list_memories(
    conn: sqlite3.Connection,
    project_id: int | None = None,
    status: str | list[str] | None = None,
    memory_type: str | None = None,
    scope: str | None = None,
    min_salience: int | None = None,
    tag: str | None = None,
    query: str | None = None,
    include_archived: bool = True,
) -> list[MemoryRecord]:
    where: list[str] = []
    params: list[Any] = []

    if project_id is not None:
        where.append("(project_id = ? OR scope IN ('global', 'hot'))")
        params.append(project_id)
    if status:
        statuses = [status] if isinstance(status, str) else status
        where.append("status IN (" + ",".join("?" for _ in statuses) + ")")
        params.extend(statuses)
    elif not include_archived:
        where.append("status NOT IN ('archived', 'rejected')")
    if memory_type:
        where.append("type = ?")
        params.append(memory_type)
    if scope:
        where.append("scope = ?")
        params.append(scope)
    if min_salience is not None:
        where.append("salience >= ?")
        params.append(min_salience)
    if tag:
        where.append("tags LIKE ?")
        params.append(f"%{tag.lower()}%")

    if query and tokenize(query):
        try:
            return list_memories_fts(conn, where, params, query)
        except sqlite3.Error:
            where.append("(content LIKE ? OR reason LIKE ? OR tags LIKE ? OR project_name LIKE ? OR source LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like, like, like, like])

    sql = "SELECT * FROM memories"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY salience DESC, updated_at DESC"
    return [memory_from_row(row) for row in conn.execute(sql, params).fetchall()]


def list_memories_fts(
    conn: sqlite3.Connection,
    where: list[str],
    params: list[Any],
    query: str,
) -> list[MemoryRecord]:
    fts_query = fts_query_from(query)
    sql = """
        SELECT m.*
        FROM memories m
        JOIN memories_fts f ON f.rowid = m.id
        WHERE memories_fts MATCH ?
    """
    all_params: list[Any] = [fts_query]
    if where:
        sql += " AND " + " AND ".join(where)
        all_params.extend(params)
    sql += " ORDER BY bm25(memories_fts), m.salience DESC, m.updated_at DESC"
    return [memory_from_row(row) for row in conn.execute(sql, all_params).fetchall()]


def fts_query_from(query: str) -> str:
    tokens = [token.replace('"', "") for token in tokenize(query)]
    return " OR ".join(f'"{token}"' for token in tokens) or query


def create_raw_log(conn: sqlite3.Connection, data: RawLogCreate | dict[str, Any]) -> RawLogRecord:
    raw_log = data if isinstance(data, RawLogCreate) else RawLogCreate(**data)
    cursor = conn.execute(
        """
        INSERT INTO raw_logs (project_id, title, content, source_type, created_at, processed, extracted_count)
        VALUES (?, ?, ?, ?, ?, 0, 0)
        """,
        (raw_log.project_id, raw_log.title, raw_log.content, raw_log.source_type, as_iso()),
    )
    conn.commit()
    return get_raw_log(conn, cursor.lastrowid)


def get_raw_log(conn: sqlite3.Connection, raw_log_id: int) -> RawLogRecord | None:
    row = conn.execute("SELECT * FROM raw_logs WHERE id = ?", (raw_log_id,)).fetchone()
    return raw_log_from_row(row) if row else None


def list_raw_logs(
    conn: sqlite3.Connection,
    processed: bool | None = None,
    project_id: int | None = None,
    limit: int | None = None,
) -> list[RawLogRecord]:
    where = []
    params: list[Any] = []
    if processed is not None:
        where.append("processed = ?")
        params.append(int(processed))
    if project_id is not None:
        where.append("project_id = ?")
        params.append(project_id)
    sql = "SELECT * FROM raw_logs"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    return [raw_log_from_row(row) for row in conn.execute(sql, params).fetchall()]


def mark_raw_log_processed(conn: sqlite3.Connection, raw_log_id: int, extracted_count: int) -> None:
    conn.execute(
        "UPDATE raw_logs SET processed = 1, extracted_count = ? WHERE id = ?",
        (extracted_count, raw_log_id),
    )
    conn.commit()


def create_context_pack(
    conn: sqlite3.Connection,
    data: ContextPackCreate | dict[str, Any],
) -> ContextPackRecord:
    pack = data if isinstance(data, ContextPackCreate) else ContextPackCreate(**data)
    cursor = conn.execute(
        """
        INSERT INTO context_packs (
            project_id, task, target_tool, desired_output, constraints, generated_content,
            memory_ids_used, created_at, export_path
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pack.project_id,
            pack.task,
            pack.target_tool,
            pack.desired_output,
            pack.constraints,
            pack.generated_content,
            json_dumps(pack.memory_ids_used),
            as_iso(),
            pack.export_path,
        ),
    )
    conn.commit()
    context_pack = get_context_pack(conn, cursor.lastrowid)
    increment_memory_usage(conn, pack.memory_ids_used, context_pack.id, pack.task, pack.target_tool)
    return context_pack


def get_context_pack(conn: sqlite3.Connection, pack_id: int) -> ContextPackRecord | None:
    row = conn.execute("SELECT * FROM context_packs WHERE id = ?", (pack_id,)).fetchone()
    return context_pack_from_row(row) if row else None


def list_context_packs(
    conn: sqlite3.Connection,
    project_id: int | None = None,
    limit: int | None = None,
) -> list[ContextPackRecord]:
    params: list[Any] = []
    sql = "SELECT * FROM context_packs"
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params.append(project_id)
    sql += " ORDER BY created_at DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    return [context_pack_from_row(row) for row in conn.execute(sql, params).fetchall()]


def increment_memory_usage(
    conn: sqlite3.Connection,
    memory_ids: Iterable[int],
    context_pack_id: int | None = None,
    task: str = "",
    target_tool: str = "",
) -> None:
    now = as_iso()
    for memory_id in memory_ids:
        conn.execute(
            """
            INSERT INTO memory_usage (memory_id, context_pack_id, task, target_tool, used_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (memory_id, context_pack_id, task, target_tool, now),
        )
        conn.execute(
            "UPDATE memories SET use_count = use_count + 1, last_used_at = ?, updated_at = ? WHERE id = ?",
            (now, now, memory_id),
        )
    conn.commit()


def upsert_prompt_template(
    conn: sqlite3.Connection,
    name: str,
    content: str,
    target_tool: str | None = None,
    path: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO prompt_templates (name, target_tool, content, path, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            target_tool = excluded.target_tool,
            content = excluded.content,
            path = excluded.path,
            updated_at = excluded.updated_at
        """,
        (name, target_tool, content, path, as_iso()),
    )
    conn.commit()


def record_maintenance_run(conn: sqlite3.Connection, run_type: str, summary: str) -> None:
    conn.execute(
        "INSERT INTO maintenance_runs (run_type, summary, created_at) VALUES (?, ?, ?)",
        (run_type, summary, as_iso()),
    )
    conn.commit()


def list_maintenance_runs(conn: sqlite3.Connection, limit: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM maintenance_runs ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()


def record_backup(conn: sqlite3.Connection, kind: str, path: str, notes: str = "") -> None:
    conn.execute(
        "INSERT INTO backups (kind, path, created_at, notes) VALUES (?, ?, ?, ?)",
        (kind, path, as_iso(), notes),
    )
    conn.commit()


def list_backups(conn: sqlite3.Connection, limit: int = 25) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM backups ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()


def copy_database_backup(conn: sqlite3.Connection, destination: Path) -> Path:
    conn.commit()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = Path(conn.execute("PRAGMA database_list").fetchone()["file"])
    shutil.copy2(source, destination)
    record_backup(conn, "sqlite", str(destination), "SQLite database copy")
    return destination


def project_from_row(row: sqlite3.Row) -> ProjectRecord:
    data = dict(row)
    data["tools_used"] = json_loads(data.get("tools_used"), [])
    data["archived"] = bool(data.get("archived"))
    return ProjectRecord(**data)


def memory_from_row(row: sqlite3.Row) -> MemoryRecord:
    data = dict(row)
    data["tags"] = json_loads(data.get("tags"), [])
    return MemoryRecord(**data)


def raw_log_from_row(row: sqlite3.Row) -> RawLogRecord:
    data = dict(row)
    data["processed"] = bool(data.get("processed"))
    return RawLogRecord(**data)


def context_pack_from_row(row: sqlite3.Row) -> ContextPackRecord:
    data = dict(row)
    data["memory_ids_used"] = json_loads(data.get("memory_ids_used"), [])
    return ContextPackRecord(**data)


def bootstrap_database(path: str | Path | None = None) -> sqlite3.Connection:
    conn = connect(path)
    initialize_database(conn)
    return conn

