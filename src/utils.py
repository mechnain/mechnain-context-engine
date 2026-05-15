from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
RAW_LOG_DIR = DATA_DIR / "raw_logs"
CONTEXT_PACK_DIR = DATA_DIR / "context_packs"
EXPORT_DIR = DATA_DIR / "exports"
BACKUP_DIR = DATA_DIR / "backups"
SEED_DIR = DATA_DIR / "seed"
MEMORY_DIR = ROOT_DIR / "memory"
PROMPTS_DIR = ROOT_DIR / "prompts"
DB_PATH = DATA_DIR / "mechnain_context_engine.sqlite"


def ensure_directories() -> None:
    for path in [
        DATA_DIR,
        RAW_LOG_DIR,
        CONTEXT_PACK_DIR,
        EXPORT_DIR,
        BACKUP_DIR,
        SEED_DIR,
        MEMORY_DIR,
        MEMORY_DIR / "projects",
        MEMORY_DIR / "archive",
        PROMPTS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def as_iso(value: datetime | None = None) -> str:
    return (value or utc_now()).astimezone(timezone.utc).isoformat()


def parse_datetime(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    if isinstance(value, str):
        cleaned = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(cleaned)
        except ValueError:
            return None
    return None


def slugify(text: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return cleaned or fallback


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text.lower())).strip()


def tokenize(text: str) -> list[str]:
    stop_words = {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "then",
        "than",
        "should",
        "would",
        "could",
        "about",
        "have",
        "has",
        "are",
        "was",
        "were",
        "not",
        "you",
        "your",
        "use",
        "using",
        "task",
    }
    return [
        word
        for word in re.findall(r"[a-zA-Z0-9_./-]{3,}", text.lower())
        if word not in stop_words
    ]


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, indent=2, default=str)


def json_loads(value: str | bytes | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def write_markdown_file(directory: Path, title: str, content: str, suffix: str = "md") -> Path:
    ensure_directories()
    timestamp = utc_now().strftime("%Y%m%d-%H%M%S")
    path = directory / f"{timestamp}-{slugify(title)}.{suffix}"
    path.write_text(content, encoding="utf-8")
    return path

