from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import anyio
import json

from backend.app.db import (
    SITES_DIR,
    get_conn,
    init_db,
    list_notebooks,
    replace_notebook_structure,
    serialize_notebook,
)
from backend.app.mkdocs_builder import build_mkdocs_site
from backend.app.ollama_service import (
    check_ollama,
    extract_syllabus_from_image,
    generate_topic_notes,
)
from backend.app.parser import (
    extract_text_from_document,
    extract_text_from_image_ocr,
    is_image_filename,
    is_supported_filename,
    parse_syllabus_text,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("notebook.api")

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
    logger.info("Notebook backend ready. Database and MkDocs sites folder initialized.")
    yield


app = FastAPI(
    title="Notebook Docs API",
    description="Syllabus PDF & Screenshot -> Real MkDocs Material Docs powered by Ollama gemma3:4b",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SITES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/site", StaticFiles(directory=str(SITES_DIR), html=True), name="mkdocs-sites")


@app.middleware("http")
async def no_cache_for_sites(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/site"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


class NotebookCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    semester: str = Field(default="Sem 5", max_length=40)
    subject: str = Field(default="Database Management System", max_length=200)


class TitlePayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)


class NotesSavePayload(BaseModel):
    markdown_notes: str


class ManualSyllabusPayload(BaseModel):
    subject: str = Field(..., min_length=1, max_length=200)
    raw_text: str = Field(..., min_length=1)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Notebook Docs API",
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
            "INSERT INTO notebooks (name, semester, subject) VALUES (?, ?, ?)",
            (payload.name.strip(), payload.semester.strip(), payload.subject.strip()),
        )
        nb = serialize_notebook(conn, cur.lastrowid)
        assert nb is not None
        logger.info("[NOTEBOOK] Created #%s '%s' (%s)", nb["id"], nb["name"], nb["semester"])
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
            detail="Upload a PDF, DOCX, TXT, or Screenshot Image (PNG, JPG, WEBP).",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        default_subject = nb["subject"] or nb["name"] or "My Subject"

    logger.info("[UPLOAD] Notebook #%d received '%s' (%d bytes)", notebook_id, filename, len(content))

    if is_image_filename(filename):
        source_type = "IMAGE"
        raw_text = extract_text_from_image_ocr(filename, content)
        if not raw_text:
            vision_res = await extract_syllabus_from_image(
                content,
                default_subject=default_subject,
                model_override=model,
            )
            raw_text = vision_res.get("raw_text", "")
        parsed = parse_syllabus_text(raw_text, default_subject=default_subject)
    else:
        source_type = Path(filename).suffix.lstrip(".").upper() or "PDF"
        raw_text = extract_text_from_document(filename, content)
        parsed = parse_syllabus_text(raw_text, default_subject=default_subject)

    logger.info(
        "[SYLLABUS] Extracted subject='%s' | units=%d | topics=%d",
        parsed["subject"],
        len(parsed["units"]),
        sum(len(u["topics"]) for u in parsed["units"]),
    )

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

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, updated)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        final_nb = serialize_notebook(conn, notebook_id)
        assert final_nb is not None
        final_nb["extracted_text"] = raw_text[:1500]
        return final_nb


@app.post("/api/notebooks/{notebook_id}/syllabus/sample")
async def api_load_sample_syllabus(notebook_id: int) -> dict[str, Any]:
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

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, updated)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


@app.post("/api/notebooks/{notebook_id}/syllabus/manual")
async def api_manual_syllabus(notebook_id: int, payload: ManualSyllabusPayload) -> dict[str, Any]:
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

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, updated)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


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
            "UPDATE topics SET markdown_notes = ?, updated_at = datetime('now') WHERE id = ?",
            (payload.markdown_notes, topic_id),
        )
        nb = serialize_notebook(conn, row["notebook_id"])
        assert nb is not None

    docs_url = build_mkdocs_site(nb)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, nb["id"]))
        return serialize_notebook(conn, nb["id"])  # type: ignore[return-value]


@app.post("/api/topics/{topic_id}/generate")
async def api_generate_single_topic(
    topic_id: int,
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, t.title AS topic_title, t.subtopics AS subtopics_json,
                   u.title AS unit_title,
                   n.id AS notebook_id, n.subject AS subject_title, n.name AS notebook_name,
                   n.semester AS semester
            FROM topics t
            JOIN units u ON t.unit_id = u.id
            JOIN notebooks n ON u.notebook_id = n.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")

    try:
        subtopics = json.loads(row["subtopics_json"] or "[]")
    except json.JSONDecodeError:
        subtopics = []

    try:
        res = await generate_topic_notes(
            subject=row["subject_title"] or row["notebook_name"],
            unit_title=row["unit_title"],
            topic_title=row["topic_title"],
            subtopics=subtopics if isinstance(subtopics, list) else [],
            semester=row["semester"],
            model_override=model,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=503,
            detail=f"Ollama generation failed ({exc}). Make sure Ollama is running locally.",
        ) from exc

    with get_conn() as conn:
        conn.execute(
            "UPDATE topics SET markdown_notes = ?, model_used = ?, updated_at = datetime('now') WHERE id = ?",
            (res["markdown"], res["model"], topic_id),
        )
        nb = serialize_notebook(conn, row["notebook_id"])
        assert nb is not None

    docs_url = build_mkdocs_site(nb)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, nb["id"]))
        return serialize_notebook(conn, nb["id"])  # type: ignore[return-value]


@app.post("/api/notebooks/{notebook_id}/build-docs")
async def api_build_notebook_docs(
    notebook_id: int,
    unit_id: int | None = Query(default=None),
    force: bool = Query(default=False),
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")

    pending: list[tuple[int, str, str, list[str]]] = []
    for unit in nb["units"]:
        if unit_id is not None and unit["id"] != unit_id:
            continue
        for topic in unit["topics"]:
            if force or not (topic.get("markdown_notes") or "").strip():
                pending.append(
                    (
                        topic["id"],
                        unit["title"],
                        topic["title"],
                        topic.get("subtopics") or [],
                    )
                )

    total = len(pending)
    logger.info(
        "[BUILD-DOCS] Notebook #%s: generating %d topic(s) and compiling MkDocs site...",
        notebook_id,
        total,
    )

    for idx, (t_id, unit_title, topic_title, subtopics) in enumerate(pending, start=1):
        logger.info("[BUILD-DOCS] Topic %d/%d: %s (%d subtopics)", idx, total, topic_title, len(subtopics))
        try:
            res = await generate_topic_notes(
                subject=nb["subject"] or nb["name"],
                unit_title=unit_title,
                topic_title=topic_title,
                subtopics=subtopics,
                semester=nb["semester"],
                model_override=model,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=503,
                detail=f"Ollama failed on '{topic_title}': {exc}. Ensure Ollama is running.",
            ) from exc

        with get_conn() as conn:
            conn.execute(
                "UPDATE topics SET markdown_notes = ?, model_used = ?, updated_at = datetime('now') WHERE id = ?",
                (res["markdown"], res["model"], t_id),
            )

    with get_conn() as conn:
        refreshed = serialize_notebook(conn, notebook_id)
        assert refreshed is not None

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, refreshed)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        final_nb = serialize_notebook(conn, notebook_id)
        assert final_nb is not None
        return final_nb
