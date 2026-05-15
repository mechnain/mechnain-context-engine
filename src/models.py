from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .utils import parse_datetime


MEMORY_TYPES = [
    "preference",
    "constraint",
    "decision",
    "failure",
    "pattern",
    "procedure",
    "prompt",
    "project_status",
    "tool_rule",
    "style_rule",
    "edge_case",
    "warning",
    "next_action",
    "resource",
    "inventory",
]

MEMORY_SCOPES = ["hot", "project", "global", "archive", "temporary"]
MEMORY_STATUSES = ["candidate", "approved", "rejected", "stale", "archived", "conflict"]
SOURCE_TYPES = [
    "ai_conversation",
    "codex_output",
    "build_log",
    "error_log",
    "readme",
    "prompt",
    "project_note",
    "manual",
]
TARGET_TOOLS = ["Codex", "ChatGPT", "Claude Code", "Cursor", "Base44", "Generic AI Agent"]

MemoryType = Literal[
    "preference",
    "constraint",
    "decision",
    "failure",
    "pattern",
    "procedure",
    "prompt",
    "project_status",
    "tool_rule",
    "style_rule",
    "edge_case",
    "warning",
    "next_action",
    "resource",
    "inventory",
]
MemoryScope = Literal["hot", "project", "global", "archive", "temporary"]
MemoryStatus = Literal["candidate", "approved", "rejected", "stale", "archived", "conflict"]


class EngineModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True)


class ProjectCreate(EngineModel):
    name: str = Field(min_length=1, max_length=180)
    description: str = ""
    active_goal: str = ""
    current_status: str = ""
    tools_used: list[str] = Field(default_factory=list)
    constraints: str = ""
    archived: bool = False

    @field_validator("tools_used", mode="before")
    @classmethod
    def normalize_tools(cls, value: Any) -> list[str]:
        return normalize_string_list(value)


class ProjectRecord(ProjectCreate):
    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def parse_dates(cls, value: Any) -> datetime | None:
        return parse_datetime(value)


class MemoryCreate(EngineModel):
    project_id: int | None = None
    project_name: str | None = None
    type: MemoryType = "pattern"
    content: str = Field(min_length=1)
    reason: str = ""
    source: str = "manual"
    tags: list[str] = Field(default_factory=list)
    salience: int = Field(default=5, ge=1, le=10)
    scope: MemoryScope = "project"
    status: MemoryStatus = "candidate"
    expires_at: datetime | None = None
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    conflict_group: str | None = None

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: Any) -> list[str]:
        return normalize_string_list(value)

    @field_validator("project_name", mode="before")
    @classmethod
    def empty_project_name_to_none(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("expires_at", mode="before")
    @classmethod
    def parse_optional_date(cls, value: Any) -> datetime | None:
        return parse_datetime(value)


class MemoryRecord(MemoryCreate):
    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_used_at: datetime | None = None
    use_count: int = 0

    @field_validator("created_at", "updated_at", "last_used_at", mode="before")
    @classmethod
    def parse_dates(cls, value: Any) -> datetime | None:
        return parse_datetime(value)


class RawLogCreate(EngineModel):
    project_id: int | None = None
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    source_type: Literal[
        "ai_conversation",
        "codex_output",
        "build_log",
        "error_log",
        "readme",
        "prompt",
        "project_note",
        "manual",
    ] = "manual"


class RawLogRecord(RawLogCreate):
    id: int
    created_at: datetime | None = None
    processed: bool = False
    extracted_count: int = 0

    @field_validator("created_at", mode="before")
    @classmethod
    def parse_created(cls, value: Any) -> datetime | None:
        return parse_datetime(value)


class ContextPackCreate(EngineModel):
    project_id: int | None = None
    task: str = Field(min_length=1)
    target_tool: Literal["Codex", "ChatGPT", "Claude Code", "Cursor", "Base44", "Generic AI Agent"]
    desired_output: str = ""
    constraints: str = ""
    generated_content: str
    memory_ids_used: list[int] = Field(default_factory=list)
    export_path: str | None = None

    @field_validator("memory_ids_used", mode="before")
    @classmethod
    def normalize_ids(cls, value: Any) -> list[int]:
        if value is None:
            return []
        if isinstance(value, str):
            loaded = json.loads(value) if value.strip().startswith("[") else []
            return [int(item) for item in loaded]
        return [int(item) for item in value]


class ContextPackRecord(ContextPackCreate):
    id: int
    created_at: datetime | None = None

    @field_validator("created_at", mode="before")
    @classmethod
    def parse_created(cls, value: Any) -> datetime | None:
        return parse_datetime(value)


class RetrievedMemory(EngineModel):
    memory: MemoryRecord
    score: float
    reasons: list[str] = Field(default_factory=list)


class GeneratedContextPack(EngineModel):
    content: str
    memory_ids_used: list[int]
    target_tool: str
    task: str


class DuplicateSuggestion(EngineModel):
    memory_a: MemoryRecord
    memory_b: MemoryRecord
    ratio: float
    reason: str


class MaintenanceSuggestion(EngineModel):
    memory: MemoryRecord
    reason: str
    suggested_action: str


class ConflictSuggestion(EngineModel):
    memory_a: MemoryRecord
    memory_b: MemoryRecord
    reason: str


def normalize_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        raw_items = value
    elif isinstance(value, (tuple, set)):
        raw_items = list(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                raw_items = json.loads(text)
            except json.JSONDecodeError:
                raw_items = [text]
        else:
            raw_items = text.replace("\n", ",").split(",")
    else:
        raw_items = [str(value)]

    normalized: list[str] = []
    seen = set()
    for item in raw_items:
        text = str(item).strip().lower().replace(" ", "_")
        if text and text not in seen:
            seen.add(text)
            normalized.append(text)
    return normalized
