from datetime import datetime, timezone

from src.memory_sync import sync_memory_markdown
from src.models import MemoryRecord


def make_memory(memory_id, type_, content, **overrides):
    data = {
        "id": memory_id,
        "project_id": None,
        "project_name": None,
        "type": type_,
        "content": content,
        "reason": "Useful durable context.",
        "source": "test",
        "tags": [],
        "salience": 8,
        "scope": "global",
        "status": "approved",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "last_used_at": None,
        "expires_at": None,
        "use_count": 0,
        "confidence": 0.8,
        "conflict_group": None,
    }
    data.update(overrides)
    return MemoryRecord(**data)


def test_sync_memory_markdown_writes_category_and_project_files(tmp_path):
    memories = [
        make_memory(1, "preference", "User prefers direct implementation steps."),
        make_memory(2, "constraint", "Avoid paid tools unless optional."),
        make_memory(3, "decision", "Preserve original Arduino filenames.", project_name="4WD Rover", scope="project"),
        make_memory(4, "failure", "Do not rename PS4_ESP32_Robot.ino.", project_name="4WD Rover", scope="project"),
        make_memory(5, "warning", "Rejected note should not sync.", status="rejected"),
        make_memory(6, "tool_rule", "Hot Codex memories must include tests.", scope="hot"),
    ]

    written = sync_memory_markdown(memories, memory_dir=tmp_path)

    assert "hot" in written
    assert "preferences" in written
    assert "global_constraints" in written
    assert "projects/4wd-rover" in written
    assert "User prefers direct implementation steps." in (tmp_path / "preferences.md").read_text()
    assert "Avoid paid tools unless optional." in (tmp_path / "global_constraints.md").read_text()
    project_text = (tmp_path / "projects" / "4wd-rover.md").read_text()
    assert "Preserve original Arduino filenames." in project_text
    assert "Do not rename PS4_ESP32_Robot.ino." in project_text
    assert "Rejected note should not sync." not in project_text

