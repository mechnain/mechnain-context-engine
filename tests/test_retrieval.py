from datetime import datetime, timezone

from src.models import MemoryRecord, ProjectRecord
from src.retrieve import retrieve_memories, score_memory


def make_memory(**overrides):
    data = {
        "id": 1,
        "project_id": 1,
        "project_name": "4WD Rover",
        "type": "constraint",
        "content": "Preserve PS4_ESP32_Robot.ino and keep Arduino build steps simple.",
        "reason": "Renaming previously broke the workflow.",
        "source": "manual",
        "tags": ["arduino", "file_names"],
        "salience": 9,
        "scope": "project",
        "status": "approved",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "last_used_at": None,
        "expires_at": None,
        "use_count": 2,
        "confidence": 0.9,
        "conflict_group": None,
    }
    data.update(overrides)
    return MemoryRecord(**data)


def test_score_memory_rewards_project_salience_scope_and_keywords():
    project = ProjectRecord(id=1, name="4WD Rover")
    memory = make_memory()

    score = score_memory(
        memory,
        task="Update Arduino rover controller without renaming the sketch",
        target_tool="Codex",
        project=project,
    )

    assert score >= 90


def test_retrieve_memories_uses_only_approved_by_default_and_orders_by_score():
    project = ProjectRecord(id=1, name="4WD Rover")
    memories = [
        make_memory(id=1, content="Avoid paid cloud tools.", salience=6, scope="global", project_id=None),
        make_memory(id=2, content="Do not rename PS4_ESP32_Robot.ino.", type="tool_rule", salience=10),
        make_memory(id=3, content="Candidate note", status="candidate", salience=10),
        make_memory(id=4, content="Archived note", status="archived", salience=10),
    ]

    results = retrieve_memories(
        memories,
        task="Codex should edit PS4_ESP32_Robot.ino",
        target_tool="Codex",
        project=project,
        max_results=3,
    )

    assert [item.memory.id for item in results] == [2, 1]

