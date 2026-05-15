from __future__ import annotations

import re
from collections.abc import Iterable

from .models import MemoryCreate, MEMORY_TYPES
from .utils import normalize_text


TRIGGER_PHRASES = [
    "remember",
    "do not",
    "don't",
    "failed",
    "failure",
    "worked",
    "decision",
    "decided",
    "next time",
    "preference",
    "prefer",
    "constraint",
    "issue",
    "problem",
    "avoid",
    "must",
    "should",
    "keep",
    "never",
    "always",
    "file name",
    "filename",
    "error",
    "fix",
    "lesson",
]

LOW_VALUE_PATTERNS = [
    re.compile(r"^worked on .+ today\.?$", re.IGNORECASE),
    re.compile(r"^made progress\.?$", re.IGNORECASE),
    re.compile(r"^continued working", re.IGNORECASE),
]

TAG_KEYWORDS = {
    "arduino": ["arduino", ".ino", "sketch"],
    "esp32": ["esp32", "esp32-cam"],
    "raspberry_pi": ["raspberry pi", "raspberry pi 5", "rpi"],
    "robotics": ["robot", "rover", "walker", "servo", "motor", "sensor"],
    "codex": ["codex"],
    "chatgpt": ["chatgpt"],
    "cursor": ["cursor"],
    "base44": ["base44"],
    "file_names": ["file name", "filename", "rename", ".ino", ".py", ".md"],
    "cad": ["cad", "fusion", "linkage"],
    "pla": ["pla"],
    "prototype": ["prototype", "flat linkage", "physical testing", "mockup"],
    "3d_printing": ["3d print", "3d printer", "print", "pla"],
    "paid_tools": ["paid", "api key", "subscription"],
    "tests": ["test", "pytest", "acceptance criteria"],
    "streamlit": ["streamlit"],
    "sqlite": ["sqlite", "fts5"],
}


def rule_based_extract(
    raw_log: str,
    project_id: int | None = None,
    project_name: str | None = None,
    source: str = "rule_based",
) -> list[MemoryCreate]:
    candidates: list[MemoryCreate] = []
    seen = set()

    for chunk in split_work_log(raw_log):
        if not has_trigger(chunk) or is_low_value(chunk):
            continue
        memory = chunk_to_memory(chunk, project_id=project_id, project_name=project_name, source=source)
        key = normalize_text(memory.content)
        if key not in seen:
            seen.add(key)
            candidates.append(memory)

    return candidates


def split_work_log(raw_log: str) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", raw_log.strip())
    chunks: list[str] = []
    for paragraph in paragraphs:
        lines = [line.strip(" -\t") for line in paragraph.splitlines() if line.strip()]
        if len(lines) == 1:
            chunks.extend(split_sentences(lines[0]))
        else:
            chunks.extend(lines)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def split_sentences(text: str) -> list[str]:
    pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    cleaned = [piece.strip() for piece in pieces if piece.strip()]
    return cleaned or [text.strip()]


def has_trigger(text: str) -> bool:
    lower = text.lower()
    return any(phrase in lower for phrase in TRIGGER_PHRASES)


def is_low_value(text: str) -> bool:
    cleaned = text.strip()
    return any(pattern.search(cleaned) for pattern in LOW_VALUE_PATTERNS)


def chunk_to_memory(
    text: str,
    project_id: int | None,
    project_name: str | None,
    source: str,
) -> MemoryCreate:
    memory_type = guess_type(text)
    content, reason = rewrite_content_and_reason(text, memory_type)
    tags = extract_tags(text + " " + content)
    salience = estimate_salience(text, memory_type, tags)
    scope = guess_scope(text, memory_type, project_id)

    return MemoryCreate(
        project_id=project_id,
        project_name=project_name,
        type=memory_type,
        content=content,
        reason=reason,
        source=source,
        tags=tags,
        salience=salience,
        scope=scope,
        status="candidate",
        confidence=0.72,
    )


def guess_type(text: str) -> str:
    lower = text.lower()
    if "prefer" in lower or "preference" in lower:
        return "preference"
    if "file name" in lower or "filename" in lower or "rename" in lower:
        return "tool_rule"
    if any(phrase in lower for phrase in ["do not", "don't", "never", "avoid"]):
        return "warning"
    if any(phrase in lower for phrase in ["failed", "failure", "error", "issue", "problem"]):
        return "failure"
    if "next time" in lower or "decided" in lower or "decision" in lower:
        return "decision"
    if "worked" in lower or "fix" in lower or "lesson" in lower:
        return "pattern"
    if "must" in lower or "constraint" in lower:
        return "constraint"
    if "always" in lower or "should" in lower or "keep" in lower:
        return "procedure"
    return "pattern"


def rewrite_content_and_reason(text: str, memory_type: str) -> tuple[str, str]:
    cleaned = text.strip().rstrip()
    filename = extract_filename(cleaned)
    lower = cleaned.lower()

    if filename and any(phrase in lower for phrase in ["do not rename", "don't rename", "never rename", "do not change"]):
        return (
            f"Preserve the filename {filename} for this project.",
            "Renaming caused confusion or broke the expected workflow.",
        )

    next_time_match = re.search(r"next time\s+(.*)", cleaned, flags=re.IGNORECASE)
    if next_time_match:
        instruction = next_time_match.group(1).strip().rstrip(".")
        if instruction.lower().startswith("use "):
            content = instruction[0].upper() + instruction[1:] + "."
        else:
            content = "Use " + instruction + "."
        return (
            content,
            "This captures a reusable next-time rule from prior work.",
        )

    if memory_type == "preference":
        return ensure_sentence(cleaned), "The user stated a durable working preference."
    if memory_type == "failure":
        return ensure_sentence(cleaned), "This records a failure or error to avoid repeating."
    if memory_type == "warning":
        return ensure_sentence(cleaned), "This warning should shape future AI-agent instructions."
    if memory_type == "constraint":
        return ensure_sentence(cleaned), "This is a constraint future outputs must respect."
    if memory_type == "decision":
        return ensure_sentence(cleaned), "This records a decision already made."
    return ensure_sentence(cleaned), "This appears reusable for future AI-agent sessions."


def ensure_sentence(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return stripped
    return stripped if stripped.endswith((".", "!", "?")) else stripped + "."


def extract_filename(text: str) -> str | None:
    match = re.search(r"\b[\w.-]+\.(?:ino|py|md|txt|json|yaml|yml|toml|js|ts|tsx|jsx|html|css)\b", text)
    return match.group(0) if match else None


def extract_tags(text: str) -> list[str]:
    lower = text.lower()
    tags: list[str] = []
    for tag, needles in TAG_KEYWORDS.items():
        if any(needle in lower for needle in needles):
            tags.append(tag)
    if not tags:
        guessed = [word for word in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{3,}", lower)[:4]]
        tags.extend(guessed)
    return tags


def estimate_salience(text: str, memory_type: str, tags: Iterable[str]) -> int:
    lower = text.lower()
    score = 5
    if memory_type in {"tool_rule", "constraint", "failure", "warning"}:
        score += 2
    if memory_type == "decision":
        score += 1
    if any(phrase in lower for phrase in ["never", "always", "do not", "don't", "must", "failed", "failure"]):
        score += 2
    if "next time" in lower or "decision" in lower or "decided" in lower:
        score += 1
    if "file_names" in tags or "paid_tools" in tags:
        score += 1
    return max(1, min(score, 10))


def guess_scope(text: str, memory_type: str, project_id: int | None) -> str:
    lower = text.lower()
    if "global" in lower or "always" in lower and project_id is None:
        return "global"
    if memory_type in {"preference", "style_rule"} and project_id is None:
        return "global"
    if "temporary" in lower:
        return "temporary"
    return "project" if project_id is not None else "global"


def validate_llm_candidate(raw: dict) -> MemoryCreate | None:
    try:
        memory_type = raw.get("type", "pattern")
        if memory_type not in MEMORY_TYPES:
            memory_type = "pattern"
        return MemoryCreate(
            project_name=raw.get("project") or raw.get("project_name"),
            type=memory_type,
            content=str(raw.get("content", "")).strip(),
            reason=str(raw.get("reason", "")).strip(),
            source="llm_extract",
            tags=raw.get("tags", []),
            salience=int(raw.get("salience", 5)),
            scope=raw.get("scope", "project"),
            status="candidate",
            confidence=float(raw.get("confidence", 0.78)),
        )
    except Exception:
        return None
