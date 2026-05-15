from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib import request

from .extract import rule_based_extract, validate_llm_candidate
from .models import MemoryCreate
from .utils import PROMPTS_DIR


def llm_available() -> tuple[bool, str]:
    if not os.getenv("OPENAI_API_KEY"):
        return False, "LLM extraction is unavailable because OPENAI_API_KEY is not set."
    return True, "LLM extraction is available."


def extract_with_optional_llm(
    raw_log: str,
    project_id: int | None = None,
    project_name: str | None = None,
    source: str = "llm_extract",
) -> tuple[list[MemoryCreate], str]:
    available, message = llm_available()
    if not available:
        return rule_based_extract(raw_log, project_id, project_name, source="rule_based_fallback"), message

    try:
        payload = call_openai(raw_log)
        parsed = parse_llm_json(payload)
        memories = [memory for item in parsed if (memory := validate_llm_candidate(item))]
        if not memories:
            raise ValueError("LLM returned no valid memories.")
        with_project = [
            memory.model_copy(
                update={
                    "project_id": project_id,
                    "project_name": memory.project_name or project_name,
                    "source": source,
                }
            )
            for memory in memories
        ]
        return with_project, "LLM extraction completed."
    except Exception as exc:
        fallback = rule_based_extract(raw_log, project_id, project_name, source="rule_based_fallback")
        return fallback, f"LLM extraction failed safely and rule-based extraction was used: {exc}"


def call_openai(raw_log: str) -> str:
    api_key = os.environ["OPENAI_API_KEY"]
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    prompt = load_extract_prompt().replace("{{RAW_LOG}}", raw_log)
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": "Return strict JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        }
    ).encode("utf-8")
    req = request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as response:
        data = json.loads(response.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def load_extract_prompt() -> str:
    path = Path(PROMPTS_DIR) / "extract_memories.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "Extract durable memories as JSON only:\n\n{{RAW_LOG}}"


def parse_llm_json(payload: str) -> list[dict[str, Any]]:
    cleaned = payload.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.removeprefix("json").strip()
    data = json.loads(cleaned)
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array.")
    return [item for item in data if isinstance(item, dict)]

