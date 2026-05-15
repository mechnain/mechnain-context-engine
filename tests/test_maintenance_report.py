from datetime import datetime, timedelta, timezone

from src.maintenance import generate_weekly_maintenance_report, save_weekly_maintenance_report
from src.models import MemoryRecord


def make_memory(memory_id, content, **overrides):
    data = {
        "id": memory_id,
        "project_id": 1,
        "project_name": "4WD Rover",
        "type": "tool_rule",
        "content": content,
        "reason": "Test memory",
        "source": "test",
        "tags": [],
        "salience": 7,
        "scope": "project",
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


def test_generate_weekly_maintenance_report_includes_action_sections():
    old_date = datetime.now(timezone.utc) - timedelta(days=120)
    memories = [
        make_memory(1, "Do not rename PS4_ESP32_Robot.ino."),
        make_memory(2, "Never rename the PS4_ESP32_Robot.ino sketch file."),
        make_memory(3, "Always rename Arduino sketches to match the new project."),
        make_memory(4, "Temporary setup note", salience=3, updated_at=old_date),
    ]

    report = generate_weekly_maintenance_report(memories)

    assert "# Weekly Memory Maintenance Report" in report
    assert "## Duplicate Candidates" in report
    assert "Memory 1" in report and "Memory 2" in report
    assert "## Conflict Warnings" in report
    assert "## Stale Suggestions" in report
    assert "Temporary setup note" in report


def test_save_weekly_maintenance_report_writes_markdown(tmp_path):
    path = save_weekly_maintenance_report(
        [make_memory(1, "Do not rename PS4_ESP32_Robot.ino.")],
        output_dir=tmp_path,
    )

    assert path.exists()
    assert path.suffix == ".md"
    assert "Weekly Memory Maintenance Report" in path.read_text()
