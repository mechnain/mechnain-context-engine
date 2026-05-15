from datetime import datetime, timezone

from src.context_pack import generate_context_pack
from src.models import MemoryRecord, ProjectRecord


def mem(memory_id, type_, content, scope="project", salience=8):
    return MemoryRecord(
        id=memory_id,
        project_id=1,
        project_name="Mechnain Context Engine",
        type=type_,
        content=content,
        reason="Relevant to future agent work.",
        source="test",
        tags=[],
        salience=salience,
        scope=scope,
        status="approved",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        last_used_at=None,
        expires_at=None,
        use_count=0,
        confidence=0.8,
        conflict_group=None,
    )


def test_generate_context_pack_contains_required_sections_and_codex_prompt():
    project = ProjectRecord(
        id=1,
        name="Mechnain Context Engine",
        description="Local-first context compiler for AI-agent work.",
        active_goal="Build a usable MVP with V2 maintenance features.",
        current_status="Core implementation in progress.",
    )
    memories = [
        mem(1, "preference", "User prefers direct implementation steps.", "global", 9),
        mem(2, "constraint", "No paid APIs are required.", "global", 10),
        mem(3, "failure", "Avoid fake dashboard buttons.", "project", 9),
        mem(4, "tool_rule", "For Codex tasks, include acceptance criteria and run instructions.", "global", 9),
    ]

    pack = generate_context_pack(
        project=project,
        task="Finish the Streamlit app",
        target_tool="Codex",
        desired_output="Working repository with tests",
        extra_constraints="Everything must run locally.",
        selected_memories=memories,
    )

    for section in [
        "# Context Pack",
        "## Target Tool",
        "## Project",
        "## User Preferences",
        "## Relevant Constraints",
        "## Known Failures / Avoid",
        "## Final Task Prompt",
    ]:
        assert section in pack.content

    assert "Do not create fake features" in pack.content
    assert pack.memory_ids_used == [1, 2, 3, 4]

