from datetime import datetime, timedelta, timezone

from src.models import MemoryRecord
from src.prune import detect_conflicts, find_duplicates, suggest_stale_memories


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


def test_find_duplicates_groups_similar_memory_content():
    memories = [
        make_memory(1, "Do not rename PS4_ESP32_Robot.ino."),
        make_memory(2, "Never rename the PS4_ESP32_Robot.ino sketch file."),
        make_memory(3, "Use Streamlit for the local app."),
    ]

    duplicates = find_duplicates(memories, threshold=0.55)

    assert duplicates
    assert {duplicates[0].memory_a.id, duplicates[0].memory_b.id} == {1, 2}


def test_detect_conflicts_flags_do_not_vs_always_rules():
    memories = [
        make_memory(1, "Do not rename PS4_ESP32_Robot.ino."),
        make_memory(2, "Always rename Arduino sketches to match the new project."),
    ]

    conflicts = detect_conflicts(memories)

    assert conflicts
    assert {conflicts[0].memory_a.id, conflicts[0].memory_b.id} == {1, 2}


def test_suggest_stale_memories_uses_age_low_salience_and_unused_state():
    old_date = datetime.now(timezone.utc) - timedelta(days=120)
    memories = [
        make_memory(1, "Temporary setup note", salience=3, updated_at=old_date),
        make_memory(2, "Important hot rule", salience=9, updated_at=old_date, use_count=5),
    ]

    stale = suggest_stale_memories(memories, older_than_days=90)

    assert [item.memory.id for item in stale] == [1]

