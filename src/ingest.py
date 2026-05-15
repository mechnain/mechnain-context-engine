from __future__ import annotations

import sqlite3

from .db import create_raw_log
from .models import RawLogCreate, RawLogRecord
from .utils import RAW_LOG_DIR, write_markdown_file


def save_raw_log(conn: sqlite3.Connection, raw_log: RawLogCreate) -> tuple[RawLogRecord, str]:
    record = create_raw_log(conn, raw_log)
    markdown = "\n".join(
        [
            f"# {record.title}",
            "",
            f"- Source type: {record.source_type}",
            f"- Project id: {record.project_id or 'global'}",
            f"- Raw log id: {record.id}",
            "",
            record.content,
            "",
        ]
    )
    path = write_markdown_file(RAW_LOG_DIR, record.title, markdown)
    return record, str(path)

