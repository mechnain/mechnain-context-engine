from __future__ import annotations

from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

from .models import ConflictSuggestion, DuplicateSuggestion, MaintenanceSuggestion, MemoryRecord
from .utils import normalize_text, tokenize


def find_duplicates(memories: list[MemoryRecord], threshold: float = 0.82) -> list[DuplicateSuggestion]:
    suggestions: list[DuplicateSuggestion] = []
    active = [memory for memory in memories if memory.status not in {"rejected", "archived"}]

    for index, memory_a in enumerate(active):
        for memory_b in active[index + 1 :]:
            if memory_a.project_id != memory_b.project_id or memory_a.type != memory_b.type:
                continue
            ratio = SequenceMatcher(
                None,
                normalize_text(memory_a.content),
                normalize_text(memory_b.content),
            ).ratio()
            token_overlap = jaccard(tokenize(memory_a.content), tokenize(memory_b.content))
            combined = max(ratio, token_overlap)
            if combined >= threshold:
                suggestions.append(
                    DuplicateSuggestion(
                        memory_a=memory_a,
                        memory_b=memory_b,
                        ratio=round(combined, 3),
                        reason="Similar content within the same project and memory type.",
                    )
                )
    suggestions.sort(key=lambda item: item.ratio, reverse=True)
    return suggestions


def suggest_stale_memories(
    memories: list[MemoryRecord],
    older_than_days: int = 90,
) -> list[MaintenanceSuggestion]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    suggestions: list[MaintenanceSuggestion] = []

    for memory in memories:
        updated = memory.updated_at or memory.created_at
        if updated and updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if (
            memory.status == "approved"
            and updated
            and updated < cutoff
            and memory.salience <= 4
            and memory.use_count == 0
            and memory.scope != "hot"
        ):
            suggestions.append(
                MaintenanceSuggestion(
                    memory=memory,
                    reason="Older than the maintenance threshold, low salience, and never used.",
                    suggested_action="mark stale or archive",
                )
            )
    return suggestions


def detect_conflicts(memories: list[MemoryRecord]) -> list[ConflictSuggestion]:
    conflicts: list[ConflictSuggestion] = []
    active = [memory for memory in memories if memory.status in {"approved", "candidate", "conflict"}]

    for index, memory_a in enumerate(active):
        for memory_b in active[index + 1 :]:
            if memory_a.project_id != memory_b.project_id or memory_a.type != memory_b.type:
                continue
            if not has_conflict_language(memory_a.content, memory_b.content):
                continue
            overlap = jaccard(tokenize(memory_a.content), tokenize(memory_b.content))
            if overlap >= 0.10:
                conflicts.append(
                    ConflictSuggestion(
                        memory_a=memory_a,
                        memory_b=memory_b,
                        reason="One memory uses avoid/do-not language while another recommends always/use language around overlapping terms.",
                    )
                )
    return conflicts


def low_salience_archive_suggestions(memories: list[MemoryRecord]) -> list[MaintenanceSuggestion]:
    return [
        MaintenanceSuggestion(
            memory=memory,
            reason="Approved memory has low salience and is not hot/global.",
            suggested_action="archive",
        )
        for memory in memories
        if memory.status == "approved" and memory.salience <= 2 and memory.scope not in {"hot", "global"}
    ]


def promote_hot_suggestions(memories: list[MemoryRecord]) -> list[MaintenanceSuggestion]:
    return [
        MaintenanceSuggestion(
            memory=memory,
            reason="High-salience approved memory has been reused several times.",
            suggested_action="promote to hot",
        )
        for memory in memories
        if memory.status == "approved" and memory.salience >= 9 and memory.use_count >= 3 and memory.scope != "hot"
    ]


def has_conflict_language(a: str, b: str) -> bool:
    a_lower = a.lower()
    b_lower = b.lower()
    neg = ["do not", "don't", "never", "avoid"]
    pos = ["always", "use", "prefer", "must", "should"]
    return (any(word in a_lower for word in neg) and any(word in b_lower for word in pos)) or (
        any(word in b_lower for word in neg) and any(word in a_lower for word in pos)
    )


def jaccard(a: list[str], b: list[str]) -> float:
    set_a = set(a)
    set_b = set(b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)
