from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.backup import (
    backup_sqlite_database,
    export_all_to_json,
    export_context_pack,
    export_memories_to_markdown,
    load_json_payload,
    restore_from_json,
)
from src.context_pack import generate_context_pack
from src.db import (
    bootstrap_database,
    create_context_pack,
    create_memory,
    list_backups,
    list_context_packs,
    list_maintenance_runs,
    list_memories,
    list_projects,
    list_raw_logs,
    mark_raw_log_processed,
    record_maintenance_run,
    update_memory,
    update_project,
)
from src.extract import rule_based_extract
from src.ingest import save_raw_log
from src.llm_extract import extract_with_optional_llm, llm_available
from src.maintenance import save_weekly_maintenance_report
from src.memory_sync import sync_memory_markdown
from src.models import (
    MEMORY_SCOPES,
    MEMORY_STATUSES,
    MEMORY_TYPES,
    SOURCE_TYPES,
    TARGET_TOOLS,
    ContextPackCreate,
    MemoryCreate,
    ProjectCreate,
    RawLogCreate,
)
from src.prune import (
    detect_conflicts,
    find_duplicates,
    low_salience_archive_suggestions,
    promote_hot_suggestions,
    suggest_stale_memories,
)
from src.retrieve import retrieve_memories
from src.seed import load_seed_data
from src.summarize import generate_project_summary
from src.templates import load_prompt_templates, tool_guidance
from src.utils import MEMORY_DIR, slugify


st.set_page_config(
    page_title="Mechnain Context Engine",
    page_icon="MCE",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    apply_theme()
    conn = bootstrap_database()
    st.sidebar.title("Mechnain Context Engine")
    st.sidebar.caption("Local-first memory/context compiler")
    pages = [
        "Dashboard",
        "Projects",
        "Inbox / Raw Logs",
        "Extract Learnings",
        "Memory Library",
        "Context Pack Builder",
        "Prompt Library",
        "Prune / Maintenance",
        "Backup / Restore",
        "How To Use",
    ]
    page = st.sidebar.radio("Navigate", pages, index=pages.index(st.session_state.get("page", "Dashboard")))
    st.session_state["page"] = page

    if page == "Dashboard":
        page_dashboard(conn)
    elif page == "Projects":
        page_projects(conn)
    elif page == "Inbox / Raw Logs":
        page_inbox(conn)
    elif page == "Extract Learnings":
        page_extract(conn)
    elif page == "Memory Library":
        page_memory_library(conn)
    elif page == "Context Pack Builder":
        page_context_pack(conn)
    elif page == "Prompt Library":
        page_prompt_library()
    elif page == "Prune / Maintenance":
        page_maintenance(conn)
    elif page == "Backup / Restore":
        page_backup_restore(conn)
    else:
        page_how_to_use()


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: #101214;
            color: #e8ecef;
        }
        [data-testid="stSidebar"] {
            background: #15191d;
            border-right: 1px solid #242a30;
        }
        div[data-testid="stMetric"] {
            background: #171c21;
            border: 1px solid #28313a;
            border-radius: 8px;
            padding: 14px;
        }
        .mce-card {
            background: #171c21;
            border: 1px solid #28313a;
            border-radius: 8px;
            padding: 16px;
            margin: 8px 0 16px 0;
        }
        .small-muted {
            color: #9ca7b1;
            font-size: 0.9rem;
        }
        .stButton > button {
            border-radius: 6px;
            border: 1px solid #3a4652;
            background: #20272e;
            color: #f4f7f9;
        }
        .stDownloadButton > button {
            border-radius: 6px;
        }
        textarea, input {
            border-radius: 6px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_dashboard(conn) -> None:
    st.title("Mechnain Context Engine")
    st.caption("A local-first context layer for people supervising AI agents.")

    projects = list_projects(conn, include_archived=True)
    memories = list_memories(conn)
    raw_logs = list_raw_logs(conn, limit=6)
    packs = list_context_packs(conn, limit=6)

    active_projects = [project for project in projects if not project.archived]
    approved = [memory for memory in memories if memory.status == "approved"]
    candidates = [memory for memory in memories if memory.status == "candidate"]
    stale = [memory for memory in memories if memory.status == "stale"]

    cols = st.columns(6)
    cols[0].metric("Projects", len(projects))
    cols[1].metric("Active", len(active_projects))
    cols[2].metric("Approved Memories", len(approved))
    cols[3].metric("Candidates", len(candidates))
    cols[4].metric("Stale", len(stale))
    cols[5].metric("Context Packs", len(packs))

    st.subheader("Quick Actions")
    q1, q2, q3, q4, q5 = st.columns(5)
    if q1.button("Create project"):
        st.session_state["page"] = "Projects"
        st.rerun()
    if q2.button("Add raw log"):
        st.session_state["page"] = "Inbox / Raw Logs"
        st.rerun()
    if q3.button("Add memory"):
        st.session_state["page"] = "Memory Library"
        st.rerun()
    if q4.button("Build context pack"):
        st.session_state["page"] = "Context Pack Builder"
        st.rerun()
    if q5.button("Load seed data"):
        result = load_seed_data(conn)
        st.success(f"Seed loaded: {result['projects']} projects and {result['memories']} memories created.")

    left, right = st.columns(2)
    with left:
        st.subheader("Recent Raw Logs")
        if raw_logs:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "id": log.id,
                            "title": log.title,
                            "source": log.source_type,
                            "processed": log.processed,
                            "extracted": log.extracted_count,
                        }
                        for log in raw_logs
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No raw logs yet. Paste one into Inbox to begin.")

    with right:
        st.subheader("Recent Context Packs")
        if packs:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "id": pack.id,
                            "tool": pack.target_tool,
                            "task": pack.task[:80],
                            "memories": len(pack.memory_ids_used),
                        }
                        for pack in packs
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No context packs generated yet.")

    st.subheader("Memories Needing Review")
    render_memory_table(candidates[:12])


def page_projects(conn) -> None:
    st.title("Projects")
    projects = list_projects(conn, include_archived=True)

    with st.expander("Create project", expanded=not projects):
        with st.form("create_project"):
            name = st.text_input("Name")
            description = st.text_area("Description")
            active_goal = st.text_area("Active goal")
            current_status = st.text_area("Current status")
            tools_used = st.text_input("Tools used", placeholder="Codex, Arduino, Streamlit")
            constraints = st.text_area("Constraints")
            submitted = st.form_submit_button("Create project")
        if submitted:
            create_project = ProjectCreate(
                name=name,
                description=description,
                active_goal=active_goal,
                current_status=current_status,
                tools_used=tools_used,
                constraints=constraints,
            )
            from src.db import create_project as db_create_project

            db_create_project(conn, create_project)
            st.success("Project created.")
            st.rerun()

    if not projects:
        st.info("No projects yet. Create one or load seed data from Dashboard.")
        return

    selected = select_project(projects, include_global=False, label="Select project")
    if not selected:
        return

    project_memories = list_memories(conn, project_id=selected.id)
    project_packs = list_context_packs(conn, project_id=selected.id)
    st.subheader(selected.name)
    c1, c2, c3 = st.columns(3)
    c1.metric("Memories", len(project_memories))
    c2.metric("Context Packs", len(project_packs))
    c3.metric("Archived", "Yes" if selected.archived else "No")

    with st.form(f"edit_project_{selected.id}"):
        name = st.text_input("Name", value=selected.name)
        description = st.text_area("Description", value=selected.description)
        active_goal = st.text_area("Active goal", value=selected.active_goal)
        current_status = st.text_area("Current status", value=selected.current_status)
        tools_used = st.text_input("Tools used", value=", ".join(selected.tools_used))
        constraints = st.text_area("Constraints", value=selected.constraints)
        archived = st.checkbox("Archived", value=selected.archived)
        save = st.form_submit_button("Save project changes")
    if save:
        update_project(
            conn,
            selected.id,
            name=name,
            description=description,
            active_goal=active_goal,
            current_status=current_status,
            tools_used=[item.strip() for item in tools_used.split(",") if item.strip()],
            constraints=constraints,
            archived=archived,
        )
        st.success("Project updated.")
        st.rerun()

    st.subheader("Project Memories")
    render_memory_table(project_memories[:30])

    st.subheader("Project Context Packs")
    render_context_pack_table(project_packs[:15])


def page_inbox(conn) -> None:
    st.title("Inbox / Raw Logs")
    projects = list_projects(conn)

    with st.form("raw_log_form"):
        title = st.text_input("Title", placeholder="Codex run: rover controller build issue")
        selected = select_project(projects, include_global=True, label="Project")
        source_type = st.selectbox("Source type", SOURCE_TYPES)
        content = st.text_area("Raw content", height=360, placeholder="Paste AI conversation, Codex output, build log, README, notes, or error text here.")
        submitted = st.form_submit_button("Save raw log")

    if submitted:
        if not title.strip() or not content.strip():
            st.error("Title and content are required.")
        else:
            raw_log, path = save_raw_log(
                conn,
                RawLogCreate(
                    project_id=selected.id if selected else None,
                    title=title,
                    content=content,
                    source_type=source_type,
                ),
            )
            st.success(f"Raw log saved as database id {raw_log.id}. Markdown copy: {path}")

    st.subheader("Recent Raw Logs")
    render_raw_log_table(list_raw_logs(conn, limit=25))


def page_extract(conn) -> None:
    st.title("Extract Learnings")
    unprocessed = list_raw_logs(conn, processed=False)
    all_candidates = list_memories(conn, status="candidate", include_archived=False)

    if not unprocessed:
        st.info("No unprocessed raw logs. Paste a new log in Inbox, or review existing candidate memories below.")
    else:
        labels = {f"{log.id}: {log.title} ({log.source_type})": log for log in unprocessed}
        selected_label = st.selectbox("Choose unprocessed raw log", list(labels.keys()))
        raw_log = labels[selected_label]
        project = None
        if raw_log.project_id:
            project = next((item for item in list_projects(conn, include_archived=True) if item.id == raw_log.project_id), None)

        with st.expander("Raw log preview", expanded=False):
            st.text_area("Content", raw_log.content, height=240, disabled=True)

        llm_ok, llm_msg = llm_available()
        extraction_mode = st.radio(
            "Extraction mode",
            ["Rule-based extraction", "LLM-assisted extraction"],
            horizontal=True,
            help=llm_msg,
        )
        if extraction_mode == "LLM-assisted extraction" and not llm_ok:
            st.warning(llm_msg + " Rule-based fallback will run.")

        if st.button("Generate candidate memories"):
            if extraction_mode == "LLM-assisted extraction":
                candidates, message = extract_with_optional_llm(
                    raw_log.content,
                    project_id=raw_log.project_id,
                    project_name=project.name if project else None,
                    source=f"raw_log:{raw_log.id}",
                )
                st.info(message)
            else:
                candidates = rule_based_extract(
                    raw_log.content,
                    project_id=raw_log.project_id,
                    project_name=project.name if project else None,
                    source=f"raw_log:{raw_log.id}",
                )
            created = [create_memory(conn, candidate) for candidate in candidates]
            mark_raw_log_processed(conn, raw_log.id, len(created))
            st.success(f"Created {len(created)} candidate memories and marked the raw log processed.")
            st.rerun()

    st.subheader("Candidate Review Queue")
    if not all_candidates:
        st.info("No candidate memories waiting for review.")
    for memory in all_candidates:
        render_memory_editor(conn, memory, key_prefix="candidate_review")


def page_memory_library(conn) -> None:
    st.title("Memory Library")
    projects = list_projects(conn, include_archived=True)

    with st.expander("Manual add memory"):
        with st.form("manual_memory"):
            selected_project = select_project(projects, include_global=True, label="Project", key="manual_project")
            memory_type = st.selectbox("Type", MEMORY_TYPES, index=MEMORY_TYPES.index("pattern"))
            scope = st.selectbox("Scope", MEMORY_SCOPES, index=MEMORY_SCOPES.index("project"))
            status = st.selectbox("Status", MEMORY_STATUSES, index=MEMORY_STATUSES.index("approved"))
            content = st.text_area("Content")
            reason = st.text_area("Reason")
            tags = st.text_input("Tags", placeholder="codex, file_names, arduino")
            salience = st.slider("Salience", 1, 10, 7)
            submitted = st.form_submit_button("Add memory")
        if submitted:
            if not content.strip():
                st.error("Memory content is required.")
            else:
                create_memory(
                    conn,
                    MemoryCreate(
                        project_id=selected_project.id if selected_project else None,
                        project_name=selected_project.name if selected_project else None,
                        type=memory_type,
                        content=content,
                        reason=reason,
                        source="manual",
                        tags=tags,
                        salience=salience,
                        scope=scope,
                        status=status,
                        confidence=0.9,
                    ),
                )
                st.success("Memory added.")
                st.rerun()

    st.subheader("Search and Filter")
    f1, f2, f3, f4, f5 = st.columns(5)
    query = f1.text_input("Search")
    selected_project = select_project(projects, include_global=True, label="Project filter", key="filter_project", column=f2)
    memory_type = f3.selectbox("Type", ["Any"] + MEMORY_TYPES)
    scope = f4.selectbox("Scope", ["Any"] + MEMORY_SCOPES)
    status = f5.selectbox("Status", ["Any"] + MEMORY_STATUSES)
    min_salience = st.slider("Minimum salience", 1, 10, 1)
    tag = st.text_input("Tag contains")

    memories = list_memories(
        conn,
        project_id=selected_project.id if selected_project else None,
        status=None if status == "Any" else status,
        memory_type=None if memory_type == "Any" else memory_type,
        scope=None if scope == "Any" else scope,
        min_salience=min_salience,
        tag=tag or None,
        query=query or None,
    )
    render_memory_table(memories)

    if st.button("Run duplicate check on visible memories"):
        duplicates = find_duplicates(memories)
        if not duplicates:
            st.success("No likely duplicates found in the visible set.")
        for item in duplicates:
            st.warning(f"Memory {item.memory_a.id} and {item.memory_b.id} look similar ({item.ratio:.2f}).")

    for memory in memories[:60]:
        render_memory_editor(conn, memory, key_prefix="library")


def page_context_pack(conn) -> None:
    st.title("Context Pack Builder")
    projects = list_projects(conn)
    if not projects:
        st.warning("Create or seed at least one project first.")
        return

    with st.form("context_pack_form"):
        project = select_project(projects, include_global=False, label="Project")
        target_tool = st.selectbox("Target tool", TARGET_TOOLS)
        st.caption(tool_guidance(target_tool))
        task = st.text_area("Task", height=120)
        desired_output = st.text_area("Desired output", height=80)
        extra_constraints = st.text_area("Optional extra constraints", height=80)
        max_memories = st.slider("Max memories to include", 3, 40, 14)
        include_candidates = st.checkbox("Include candidate memories", value=False)
        submitted = st.form_submit_button("Generate context pack")

    if submitted:
        memories = list_memories(
            conn,
            project_id=project.id,
            include_archived=False,
        )
        retrieved = retrieve_memories(
            memories,
            task=task,
            target_tool=target_tool,
            project=project,
            max_results=max_memories,
            include_candidates=include_candidates,
        )
        selected_memories = [item.memory for item in retrieved]
        pack = generate_context_pack(
            project=project,
            task=task,
            target_tool=target_tool,
            desired_output=desired_output,
            extra_constraints=extra_constraints,
            selected_memories=selected_memories,
        )
        st.session_state["generated_pack"] = pack.model_dump()
        st.session_state["generated_pack_meta"] = {
            "project_id": project.id,
            "task": task,
            "target_tool": target_tool,
            "desired_output": desired_output,
            "constraints": extra_constraints,
            "retrieved": [
                {"id": item.memory.id, "score": item.score, "reason": ", ".join(item.reasons)}
                for item in retrieved
            ],
        }

    if "generated_pack" in st.session_state:
        pack_data = st.session_state["generated_pack"]
        meta = st.session_state["generated_pack_meta"]
        st.subheader("Generated Context Pack")
        st.text_area("Copyable context pack", pack_data["content"], height=620)
        if meta["retrieved"]:
            st.caption("Retrieved memories")
            st.dataframe(pd.DataFrame(meta["retrieved"]), use_container_width=True, hide_index=True)

        c1, c2, c3, c4 = st.columns(4)
        if c1.button("Save context pack"):
            record = create_context_pack(
                conn,
                ContextPackCreate(
                    project_id=meta["project_id"],
                    task=meta["task"],
                    target_tool=meta["target_tool"],
                    desired_output=meta["desired_output"],
                    constraints=meta["constraints"],
                    generated_content=pack_data["content"],
                    memory_ids_used=pack_data["memory_ids_used"],
                ),
            )
            st.success(f"Saved context pack {record.id}.")
        if c2.button("Export .md"):
            path = export_context_pack(pack_data["content"], meta["task"], "md")
            st.success(f"Markdown exported: {path}")
        if c3.button("Export .txt"):
            path = export_context_pack(pack_data["content"], meta["task"], "txt")
            st.success(f"Text exported: {path}")
        c4.download_button(
            "Download markdown",
            data=pack_data["content"],
            file_name=f"{slugify(meta['task'])}-context-pack.md",
            mime="text/markdown",
        )


def page_prompt_library() -> None:
    st.title("Prompt Library")
    templates = load_prompt_templates()
    if not templates:
        st.warning("No prompt templates found in /prompts.")
        return
    selected = st.selectbox("Prompt template", list(templates.keys()))
    content = templates[selected]
    st.text_area("Template content", content, height=620)
    st.download_button(
        "Download prompt",
        data=content,
        file_name=selected,
        mime="text/markdown",
    )


def page_maintenance(conn) -> None:
    st.title("Prune / Maintenance")
    projects = list_projects(conn, include_archived=True)
    memories = list_memories(conn)

    st.subheader("Weekly Maintenance Outputs")
    c1, c2 = st.columns(2)
    if c1.button("Sync approved memories to Markdown"):
        written = sync_memory_markdown(memories)
        record_maintenance_run(conn, "memory_markdown_sync", f"Synced {len(written)} Markdown files")
        st.success(f"Synced {len(written)} Markdown files under {MEMORY_DIR}.")
        st.write({key: str(path) for key, path in written.items()})
    if c2.button("Export weekly maintenance report"):
        path = save_weekly_maintenance_report(memories)
        record_maintenance_run(conn, "weekly_report", str(path))
        st.success(f"Weekly maintenance report exported: {path}")
        st.download_button(
            "Download latest report",
            data=Path(path).read_text(encoding="utf-8"),
            file_name=Path(path).name,
            mime="text/markdown",
        )

    st.subheader("Duplicate Detection")
    duplicates = find_duplicates(memories)
    if duplicates:
        for item in duplicates[:20]:
            with st.expander(f"Duplicate candidate: {item.memory_a.id} + {item.memory_b.id} ({item.ratio:.2f})"):
                st.write(item.memory_a.content)
                st.write(item.memory_b.content)
                merged = st.text_area(
                    "Merged content",
                    value=item.memory_a.content if len(item.memory_a.content) >= len(item.memory_b.content) else item.memory_b.content,
                    key=f"merge_{item.memory_a.id}_{item.memory_b.id}",
                )
                c1, c2 = st.columns(2)
                if c1.button("Merge into first and archive second", key=f"merge_btn_{item.memory_a.id}_{item.memory_b.id}"):
                    update_memory(conn, item.memory_a.id, content=merged, status="approved")
                    update_memory(conn, item.memory_b.id, status="archived")
                    record_maintenance_run(conn, "duplicate_merge", f"Merged {item.memory_b.id} into {item.memory_a.id}")
                    st.success("Merged and archived duplicate.")
                    st.rerun()
                if c2.button("Archive second", key=f"archive_dup_{item.memory_b.id}"):
                    update_memory(conn, item.memory_b.id, status="archived")
                    st.success("Archived duplicate candidate.")
                    st.rerun()
    else:
        st.info("No duplicate suggestions right now.")

    st.subheader("Stale and Low-Salience Suggestions")
    stale = suggest_stale_memories(memories)
    low = low_salience_archive_suggestions(memories)
    for suggestion in stale + low:
        st.write(f"Memory {suggestion.memory.id}: {suggestion.reason}")
        c1, c2 = st.columns(2)
        if c1.button("Mark stale", key=f"stale_{suggestion.memory.id}"):
            update_memory(conn, suggestion.memory.id, status="stale")
            st.rerun()
        if c2.button("Archive", key=f"archive_low_{suggestion.memory.id}"):
            update_memory(conn, suggestion.memory.id, status="archived")
            st.rerun()
    if not stale and not low:
        st.info("No stale or low-salience archive suggestions.")

    st.subheader("Conflict Detection")
    conflicts = detect_conflicts(memories)
    if conflicts:
        for item in conflicts[:20]:
            with st.expander(f"Possible conflict: {item.memory_a.id} and {item.memory_b.id}"):
                st.write(item.reason)
                st.write(item.memory_a.content)
                st.write(item.memory_b.content)
                if st.button("Mark both as conflict", key=f"conflict_{item.memory_a.id}_{item.memory_b.id}"):
                    group = f"conflict-{item.memory_a.id}-{item.memory_b.id}"
                    update_memory(conn, item.memory_a.id, status="conflict", conflict_group=group)
                    update_memory(conn, item.memory_b.id, status="conflict", conflict_group=group)
                    record_maintenance_run(conn, "conflict_mark", group)
                    st.rerun()
    else:
        st.info("No conflicts detected.")

    st.subheader("Hot Memory Promotions")
    promotions = promote_hot_suggestions(memories)
    if promotions:
        for suggestion in promotions:
            st.write(f"Memory {suggestion.memory.id}: {suggestion.reason}")
            if st.button("Promote to hot", key=f"hot_{suggestion.memory.id}"):
                update_memory(conn, suggestion.memory.id, scope="hot")
                st.rerun()
    else:
        st.info("No hot promotion suggestions right now.")

    st.subheader("Project Summary Generator")
    selected = select_project(projects, include_global=False, label="Project to summarize", key="summary_project")
    if selected and st.button("Generate project summary"):
        project_memories = list_memories(conn, project_id=selected.id, status="approved")
        project_logs = list_raw_logs(conn, project_id=selected.id, limit=5)
        summary = generate_project_summary(selected, project_memories, project_logs)
        summary_path = MEMORY_DIR / "projects" / f"{slugify(selected.name)}-summary.md"
        summary_path.write_text(summary, encoding="utf-8")
        create_memory(
            conn,
            MemoryCreate(
                project_id=selected.id,
                project_name=selected.name,
                type="project_status",
                content=f"Latest project summary saved at {summary_path}.",
                reason="Generated during maintenance.",
                source="maintenance",
                tags=["summary"],
                salience=7,
                scope="project",
                status="approved",
            ),
        )
        record_maintenance_run(conn, "project_summary", f"Generated summary for {selected.name}")
        st.success(f"Project summary written to {summary_path}")
        st.markdown(summary)

    st.subheader("Maintenance History")
    runs = list_maintenance_runs(conn)
    if runs:
        st.dataframe(pd.DataFrame([dict(row) for row in runs]), use_container_width=True, hide_index=True)


def page_backup_restore(conn) -> None:
    st.title("Backup / Restore")
    c1, c2, c3 = st.columns(3)
    if c1.button("Export all database content to JSON"):
        path = export_all_to_json(conn)
        st.success(f"Full JSON export written to {path}")
    if c2.button("Export approved memories to Markdown"):
        path = export_memories_to_markdown(conn)
        st.success(f"Markdown export written to {path}")
    if c3.button("Backup SQLite DB"):
        path = backup_sqlite_database(conn)
        st.success(f"SQLite backup written to {path}")

    st.subheader("Restore from JSON Backup")
    uploaded = st.file_uploader("Upload JSON export", type=["json"])
    wipe = st.checkbox("Wipe existing data before restore")
    confirm = st.text_input("Type RESTORE to confirm restore")
    if uploaded and st.button("Restore JSON backup"):
        if confirm != "RESTORE":
            st.error("Type RESTORE to confirm. Existing data is not changed.")
        else:
            payload = load_json_payload(uploaded.read().decode("utf-8"))
            counts = restore_from_json(conn, payload, wipe_existing=wipe)
            st.success(f"Restore complete: {counts}")

    st.subheader("Backup History")
    backups = list_backups(conn)
    if backups:
        st.dataframe(pd.DataFrame([dict(row) for row in backups]), use_container_width=True, hide_index=True)
    else:
        st.info("No backups recorded yet.")


def page_how_to_use() -> None:
    st.title("How To Use")
    st.markdown(
        """
### The Workflow

1. Create a project.
2. Paste a raw conversation, Codex output, build note, or error log into Inbox.
3. Go to Extract Learnings.
4. Generate candidate memories.
5. Approve only memories that are durable and useful.
6. Go to Context Pack Builder.
7. Select project, target tool, and task.
8. Generate a context pack.
9. Copy the Final Task Prompt into Codex/ChatGPT/Cursor/Base44.
10. After the AI-agent run, paste the result back into Inbox.
11. Extract new memories.
12. Prune weekly.

### Good Memory Rule

Bad memory:

`Worked on robot today.`

Good memory:

`For the 4WD Rover, preserve the existing PS4_ESP32_Robot.ino filename because the controller setup depends on it.`

### With Codex

Build a context pack for the exact repo task. Paste the Final Task Prompt into Codex before implementation. After Codex finishes, paste its final output or build errors back into Inbox.

### With ChatGPT

Use ChatGPT context packs for planning, writing, debugging explanations, and decision support. Keep the task narrow so the pack does not become a memory dump.

### With Cursor

Use Cursor packs when editing an existing codebase. The generated prompt emphasizes file inspection, minimal edits, preserving names, and explaining changed files.

### With Base44

Use Base44 packs for product screens, data models, and app flows. The generated prompt pushes for real screens and useful data structures instead of decorative dashboard filler.

### Maintenance

Run weekly pruning. Merge duplicates, archive low-salience stale memories, mark conflicts, and promote frequently reused high-salience rules to hot memory.
        """
    )


def select_project(projects, include_global: bool, label: str, key: str | None = None, column=None):
    target = column if column is not None else st
    options = (["Global / none"] if include_global else []) + [project.name for project in projects]
    selected = target.selectbox(label, options, key=key)
    if selected == "Global / none":
        return None
    return next((project for project in projects if project.name == selected), None)


def render_memory_table(memories) -> None:
    if not memories:
        st.info("No memories match this view.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "id": memory.id,
                    "project": memory.project_name or "Global",
                    "type": memory.type,
                    "scope": memory.scope,
                    "status": memory.status,
                    "salience": memory.salience,
                    "uses": memory.use_count,
                    "content": memory.content,
                }
                for memory in memories
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )


def render_context_pack_table(packs) -> None:
    if not packs:
        st.info("No context packs yet.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "id": pack.id,
                    "tool": pack.target_tool,
                    "task": pack.task,
                    "memory_ids_used": ", ".join(str(item) for item in pack.memory_ids_used),
                    "created_at": pack.created_at,
                }
                for pack in packs
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )


def render_raw_log_table(logs) -> None:
    if not logs:
        st.info("No raw logs yet.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "id": log.id,
                    "project_id": log.project_id,
                    "title": log.title,
                    "source": log.source_type,
                    "processed": log.processed,
                    "extracted_count": log.extracted_count,
                    "created_at": log.created_at,
                }
                for log in logs
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )


def render_memory_editor(conn, memory, key_prefix: str) -> None:
    with st.expander(f"{memory.id} | {memory.type} | {memory.status} | {memory.content[:90]}"):
        with st.form(f"{key_prefix}_edit_{memory.id}"):
            memory_type = st.selectbox("Type", MEMORY_TYPES, index=MEMORY_TYPES.index(memory.type), key=f"{key_prefix}_type_{memory.id}")
            scope = st.selectbox("Scope", MEMORY_SCOPES, index=MEMORY_SCOPES.index(memory.scope), key=f"{key_prefix}_scope_{memory.id}")
            status = st.selectbox("Status", MEMORY_STATUSES, index=MEMORY_STATUSES.index(memory.status), key=f"{key_prefix}_status_{memory.id}")
            content = st.text_area("Content", value=memory.content, key=f"{key_prefix}_content_{memory.id}")
            reason = st.text_area("Reason", value=memory.reason, key=f"{key_prefix}_reason_{memory.id}")
            tags = st.text_input("Tags", value=", ".join(memory.tags), key=f"{key_prefix}_tags_{memory.id}")
            salience = st.slider("Salience", 1, 10, int(memory.salience), key=f"{key_prefix}_salience_{memory.id}")
            save = st.form_submit_button("Save memory")
        if save:
            update_memory(
                conn,
                memory.id,
                type=memory_type,
                scope=scope,
                status=status,
                content=content,
                reason=reason,
                tags=[item.strip() for item in tags.split(",") if item.strip()],
                salience=salience,
            )
            st.success("Memory saved.")
            st.rerun()

        c1, c2, c3, c4, c5 = st.columns(5)
        if c1.button("Approve", key=f"{key_prefix}_approve_{memory.id}"):
            update_memory(conn, memory.id, status="approved")
            st.rerun()
        if c2.button("Reject", key=f"{key_prefix}_reject_{memory.id}"):
            update_memory(conn, memory.id, status="rejected")
            st.rerun()
        if c3.button("Archive", key=f"{key_prefix}_archive_{memory.id}"):
            update_memory(conn, memory.id, status="archived", scope="archive")
            st.rerun()
        if c4.button("Mark stale", key=f"{key_prefix}_stale_{memory.id}"):
            update_memory(conn, memory.id, status="stale")
            st.rerun()
        if c5.button("Promote hot", key=f"{key_prefix}_hot_{memory.id}"):
            update_memory(conn, memory.id, scope="hot", status="approved")
            st.rerun()


if __name__ == "__main__":
    main()
