from pathlib import Path

import pytest
from pydantic import ValidationError

from src.db import connect, initialize_database, table_counts
from src.models import MemoryCreate


def test_memory_create_validates_salience_and_normalizes_tags():
    memory = MemoryCreate(
        project_id=1,
        project_name="4WD Rover",
        type="tool_rule",
        content="Preserve the filename PS4_ESP32_Robot.ino for this project.",
        reason="The controller setup expects that filename.",
        source="manual",
        tags="file_names, codex, arduino",
        salience=9,
        scope="project",
        status="candidate",
    )

    assert memory.tags == ["file_names", "codex", "arduino"]
    assert memory.salience == 9


def test_memory_create_rejects_invalid_status_and_salience():
    with pytest.raises(ValidationError):
        MemoryCreate(
            type="decision",
            content="Use the current project structure.",
            reason="Keeps Codex edits focused.",
            salience=11,
            scope="project",
            status="invented",
        )


def test_database_initialization_creates_required_tables(tmp_path: Path):
    db_path = tmp_path / "memory.db"
    with connect(db_path) as conn:
        initialize_database(conn)
        counts = table_counts(conn)

    for table in [
        "projects",
        "memories",
        "raw_logs",
        "context_packs",
        "memory_usage",
        "prompt_templates",
        "maintenance_runs",
        "backups",
    ]:
        assert table in counts

