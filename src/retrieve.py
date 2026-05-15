from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .models import MemoryRecord, ProjectRecord, RetrievedMemory
from .utils import tokenize


@dataclass(frozen=True)
class QueryContext:
    task: str
    target_tool: str
    project: ProjectRecord | None = None


def score_memory(
    memory: MemoryRecord,
    task: str,
    target_tool: str = "Generic AI Agent",
    project: ProjectRecord | None = None,
    fts_score: float = 0.0,
) -> float:
    score, _ = score_memory_with_reasons(
        memory=memory,
        task=task,
        target_tool=target_tool,
        project=project,
        fts_score=fts_score,
    )
    return score


def score_memory_with_reasons(
    memory: MemoryRecord,
    task: str,
    target_tool: str = "Generic AI Agent",
    project: ProjectRecord | None = None,
    fts_score: float = 0.0,
) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []

    if project and (memory.project_id == project.id or memory.project_name == project.name):
        score += 30
        reasons.append("same project")
    elif memory.scope == "global":
        score += 8
        reasons.append("global memory")

    if memory.scope == "hot":
        score += 20
        reasons.append("hot")
    elif memory.scope == "global":
        score += 15
        reasons.append("global scope")

    score += memory.salience * 5
    reasons.append(f"salience {memory.salience}")

    keyword_count = keyword_match_count(task, memory)
    if keyword_count:
        score += keyword_count * 3
        reasons.append(f"{keyword_count} keyword matches")

    if fts_score:
        score += min(15, fts_score)
        reasons.append("fts match")

    if memory.use_count:
        score += memory.use_count * 1.5
        reasons.append("used before")

    if type_matches_task(memory, task, target_tool):
        score += 10
        reasons.append("type/tool fit")

    recency_bonus = calculate_recency_bonus(memory.updated_at or memory.created_at)
    if recency_bonus:
        score += recency_bonus
        reasons.append("recent")

    if memory.status == "stale":
        score -= 40
        reasons.append("stale penalty")
    elif memory.status == "archived":
        score -= 80
        reasons.append("archived penalty")
    elif memory.status == "rejected":
        score -= 100
        reasons.append("rejected penalty")
    elif memory.status == "conflict":
        score -= 35
        reasons.append("conflict penalty")
    elif memory.status == "candidate":
        score -= 15
        reasons.append("candidate penalty")

    return score, reasons


def retrieve_memories(
    memories: list[MemoryRecord],
    task: str,
    target_tool: str,
    project: ProjectRecord | None = None,
    max_results: int = 12,
    include_candidates: bool = False,
) -> list[RetrievedMemory]:
    results: list[RetrievedMemory] = []

    for memory in memories:
        if memory.status != "approved":
            if not (include_candidates and memory.status == "candidate"):
                continue
        score, reasons = score_memory_with_reasons(memory, task=task, target_tool=target_tool, project=project)
        if score > 0:
            results.append(RetrievedMemory(memory=memory, score=score, reasons=reasons))

    results.sort(key=lambda item: item.score, reverse=True)
    return results[:max_results]


def keyword_match_count(task: str, memory: MemoryRecord) -> int:
    task_tokens = set(tokenize(task))
    memory_tokens = set(
        tokenize(" ".join([memory.content, memory.reason, " ".join(memory.tags), memory.project_name or ""]))
    )
    return len(task_tokens & memory_tokens)


def type_matches_task(memory: MemoryRecord, task: str, target_tool: str) -> bool:
    lower_task = f"{task} {target_tool}".lower()
    if memory.type == "tool_rule" and target_tool.lower() in lower_task:
        return True
    if memory.type == "failure" and any(word in lower_task for word in ["fix", "debug", "avoid", "error"]):
        return True
    if memory.type == "constraint" and any(word in lower_task for word in ["build", "implement", "create", "generate"]):
        return True
    if memory.type == "prompt" and any(word in lower_task for word in ["prompt", "agent", "codex", "chatgpt"]):
        return True
    if memory.type == "inventory" and any(word in lower_task for word in ["hardware", "robot", "build", "parts"]):
        return True
    return target_tool.lower() in " ".join(memory.tags).lower() or target_tool.lower() in memory.content.lower()


def calculate_recency_bonus(value: datetime | None) -> float:
    if value is None:
        return 0.0
    now = datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    days = (now - value).days
    if days <= 7:
        return 8.0
    if days <= 30:
        return 5.0
    if days <= 90:
        return 2.0
    return 0.0
