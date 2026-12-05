from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.db import (
    get_conn,
    init_db,
    list_notebooks,
    replace_notebook_structure,
    serialize_notebook,
)
from backend.app.ollama_service import (
    check_ollama,
    extract_syllabus_from_image,
    stream_topic_notes,
)
from backend.app.parser import (
    extract_text_from_document,
    is_image_filename,
    is_supported_filename,
    parse_syllabus_text,
)

SAMPLE_UNIT1_DBMS = """Subject: Database Management System

Unit 1: Introduction to DBMS
Database Fundamentals
Database Architecture
Data Models
ER Model
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Notebook API",
    description="Simple syllabus-to-MkDocs streaming notes powered by Ollama gemma3:4b",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NotebookCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    subject: str = Field(default="Database Management System", max_length=200)


class TitlePayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)


class NotesSavePayload(BaseModel):
    markdown_notes: str


class ManualSyllabusPayload(BaseModel):
    subject: str = Field(..., min_length=1, max_length=200)
    raw_text: str = Field(..., min_length=1)


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "topic"


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Notebook API",
        "status": "ok",
        "docs": "/docs",
        "frontend": "http://localhost:5173",
    }


@app.get("/api/health")
async def health(model: str | None = Query(default=None)) -> dict[str, Any]:
    ollama = await check_ollama(model_override=model)
    return {"status": "ok", "ollama": ollama}


@app.get("/api/notebooks")
def api_list_notebooks() -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_notebooks(conn)


@app.post("/api/notebooks", status_code=201)
def api_create_notebook(payload: NotebookCreate) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO notebooks (name, subject) VALUES (?, ?)",
            (payload.name.strip(), payload.subject.strip()),
        )
        nb = serialize_notebook(conn, cur.lastrowid)
        assert nb is not None
        return nb


@app.delete("/api/notebooks/{notebook_id}")
def api_delete_notebook(notebook_id: int) -> dict[str, bool]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        return {"deleted": True}


@app.post("/api/notebooks/{notebook_id}/syllabus/upload")
async def api_upload_syllabus(
    notebook_id: int,
    file: UploadFile = File(...),
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    filename = Path(file.filename or "syllabus.txt").name
    if not is_supported_filename(filename):
        raise HTTPException(
            status_code=400,
            detail="Upload a PDF, DOCX, TXT, or Image (PNG, JPG, WEBP) syllabus.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        default_subject = nb["subject"] or "My Subject"

    if is_image_filename(filename):
        vision_res = await extract_syllabus_from_image(
            content,
            default_subject=default_subject,
            model_override=model,
        )
        raw_text = vision_res.get("raw_text", "")
        source_type = "IMAGE"
        parsed = parse_syllabus_text(raw_text, default_subject=default_subject)
        if not vision_res.get("used_vision"):
            parsed["warning"] = vision_res.get("error") or "Vision extraction unavailable."
    else:
        raw_text = extract_text_from_document(filename, content)
        source_type = Path(filename).suffix.lstrip(".").upper() or "PDF"
        parsed = parse_syllabus_text(raw_text, default_subject=default_subject)

    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=parsed["subject"],
            source_filename=filename,
            source_type=source_type,
            units_data=parsed["units"],
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        if parsed.get("warning"):
            updated["warning"] = parsed["warning"]
        return updated


@app.post("/api/notebooks/{notebook_id}/syllabus/sample")
def api_load_sample_syllabus(notebook_id: int) -> dict[str, Any]:
    parsed = parse_syllabus_text(SAMPLE_UNIT1_DBMS, default_subject="Database Management System")
    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=parsed["subject"],
            source_filename="AKTU_DBMS_Unit1_Sample.pdf",
            source_type="SAMPLE",
            units_data=parsed["units"],
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        return updated


@app.post("/api/notebooks/{notebook_id}/syllabus/manual")
def api_manual_syllabus(notebook_id: int, payload: ManualSyllabusPayload) -> dict[str, Any]:
    parsed = parse_syllabus_text(payload.raw_text, default_subject=payload.subject.strip())
    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=payload.subject.strip(),
            source_filename="Manual_Outline.txt",
            source_type="MANUAL",
            units_data=parsed["units"],
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        return updated


@app.post("/api/notebooks/{notebook_id}/units")
def api_add_unit(notebook_id: int, payload: TitlePayload) -> dict[str, Any]:
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        conn.execute(
            "INSERT INTO units (notebook_id, title, sort_order) VALUES (?, ?, ?)",
            (notebook_id, payload.title.strip(), len(nb["units"])),
        )
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


@app.post("/api/units/{unit_id}/topics")
def api_add_topic(unit_id: int, payload: TitlePayload) -> dict[str, Any]:
    with get_conn() as conn:
        unit = conn.execute("SELECT * FROM units WHERE id = ?", (unit_id,)).fetchone()
        if unit is None:
            raise HTTPException(status_code=404, detail="Unit not found.")
        count = conn.execute(
            "SELECT COUNT(*) FROM topics WHERE unit_id = ?", (unit_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO topics (unit_id, title, sort_order) VALUES (?, ?, ?)",
            (unit_id, payload.title.strip(), count),
        )
        return serialize_notebook(conn, unit["notebook_id"])  # type: ignore[return-value]


@app.patch("/api/topics/{topic_id}")
def api_rename_topic(topic_id: int, payload: TitlePayload) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, u.notebook_id
            FROM topics t JOIN units u ON t.unit_id = u.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        conn.execute(
            "UPDATE topics SET title = ?, updated_at = datetime('now') WHERE id = ?",
            (payload.title.strip(), topic_id),
        )
        return serialize_notebook(conn, row["notebook_id"])  # type: ignore[return-value]


@app.delete("/api/topics/{topic_id}")
def api_delete_topic(topic_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, u.notebook_id
            FROM topics t JOIN units u ON t.unit_id = u.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
        return serialize_notebook(conn, row["notebook_id"])  # type: ignore[return-value]


@app.put("/api/topics/{topic_id}/notes")
def api_save_topic_notes(topic_id: int, payload: NotesSavePayload) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM topics WHERE id = ?", (topic_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        conn.execute(
            "UPDATE topics SET markdown_notes = ?, updated_at = datetime('now') WHERE id = ?",
            (payload.markdown_notes, topic_id),
        )
        updated = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
        return dict(updated)  # type: ignore[arg-type]


@app.post("/api/topics/{topic_id}/stream")
async def api_stream_topic_notes(
    topic_id: int,
    mode: str = Query(default="easy"),
    model: str | None = Query(default=None),
) -> StreamingResponse:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, t.title AS topic_title, u.title AS unit_title,
                   n.subject AS subject_title, n.name AS notebook_name
            FROM topics t
            JOIN units u ON t.unit_id = u.id
            JOIN notebooks n ON u.notebook_id = n.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")

        subject = row["subject_title"] or row["notebook_name"]
        unit_title = row["unit_title"]
        topic_title = row["topic_title"]

    async def event_stream():
        chunks: list[str] = []
        used_model = model or "gemma3:4b"
        async for evt in stream_topic_notes(
            subject=subject,
            unit_title=unit_title,
            topic_title=topic_title,
            mode=mode,
            model_override=model,
        ):
            if evt["type"] == "token":
                chunks.append(evt["text"])
                used_model = evt.get("model", used_model)
            yield f"data: {json.dumps(evt)}\n\n"

        full_markdown = "".join(chunks).strip()
        if full_markdown:
            with get_conn() as conn:
                conn.execute(
                    "UPDATE topics SET markdown_notes = ?, model_used = ?, updated_at = datetime('now') WHERE id = ?",
                    (full_markdown, used_model, topic_id),
                )

        yield f"data: {json.dumps({'type': 'done', 'model': used_model, 'markdown': full_markdown})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/notebooks/{notebook_id}/export/mkdocs")
def api_export_mkdocs(notebook_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")

    files: dict[str, str] = {}
    yml_lines = [
        f"site_name: {nb['name']}",
        "theme:",
        "  name: material",
        "markdown_extensions:",
        "  - pymdownx.superfences:",
        "      custom_fences:",
        "        - name: mermaid",
        "          class: mermaid",
        "nav:",
    ]

    for unit in nb["units"]:
        u_slug = _slugify(unit["title"])
        yml_lines.append(f"  - {unit['title']}:")
        for topic in unit["topics"]:
            t_slug = _slugify(topic["title"])
            rel = f"{u_slug}/{t_slug}.md"
            body = topic["markdown_notes"].strip() or f"_Notes not generated yet._"
            files[rel] = f"# {topic['title']}\n\n{body}\n"
            yml_lines.append(f"      - {topic['title']}: {rel}")

    return {"mkdocs_yml": "\n".join(yml_lines) + "\n", "files": files}
