from src.extract import rule_based_extract


def test_rule_based_extraction_preserves_important_filename_rule():
    raw_log = "Do not rename PS4_ESP32_Robot.ino again."

    candidates = rule_based_extract(
        raw_log,
        project_id=7,
        project_name="4WD Rover",
        source="raw_log:1",
    )

    assert len(candidates) == 1
    memory = candidates[0]
    assert memory.type == "tool_rule"
    assert "PS4_ESP32_Robot.ino" in memory.content
    assert memory.salience >= 8
    assert memory.scope == "project"
    assert "file_names" in memory.tags


def test_rule_based_extraction_detects_prototype_decision():
    raw_log = "Next time use a simple PLA flat linkage before optimizing the full CAD."

    candidates = rule_based_extract(
        raw_log,
        project_id=3,
        project_name="Mechnain Walker V1.0",
        source="raw_log:2",
    )

    assert len(candidates) == 1
    memory = candidates[0]
    assert memory.type in {"decision", "procedure", "pattern"}
    assert "PLA flat linkage" in memory.content
    assert "prototype" in memory.tags
    assert memory.salience >= 7


def test_rule_based_extraction_ignores_low_value_status_line():
    raw_log = "Worked on robot today.\nThe weather was fine."

    candidates = rule_based_extract(raw_log, project_name="4WD Rover")

    assert candidates == []


def test_rule_based_extraction_splits_short_multi_sentence_logs():
    raw_log = (
        "Do not rename PS4_ESP32_Robot.ino again. "
        "Next time use a simple PLA flat linkage before optimizing the full CAD."
    )

    candidates = rule_based_extract(raw_log, project_id=1, project_name="4WD Rover")

    assert len(candidates) == 2
