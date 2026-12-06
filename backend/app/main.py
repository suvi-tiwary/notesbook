from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import anyio
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.db import (
    SITES_DIR,
    get_conn,
    get_llm_settings,
    get_notebook_rag_chunks,
    init_db,
    list_notebooks,
    replace_notebook_structure,
    save_llm_settings,
    serialize_notebook,
)
from backend.app.llm import LLMProvider, OllamaProvider, create_llm_provider
from backend.app.mkdocs_builder import build_mkdocs_site
from backend.app.ollama_service import check_ollama, clean_markdown_output
from backend.app.parser import (
    extract_text_from_document,
    extract_text_from_image_ocr,
    is_image_filename,
    is_supported_filename,
)
from backend.app.rag import RagTitanEngine
from backend.app.services.enhancement_pipeline import run_topic_enhancement_pipeline
from backend.app.services.syllabus_analyzer import analyze_syllabus

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("notebook.api")
rag_engine = RagTitanEngine()

SAMPLE_UNIT1_DBMS = """Subject: Database Management System

Unit 1: Introduction to DBMS
Introduction: Overview, Database System vs File System, Database System Concept and Architecture
Data Modeling: ER Model Concepts, Notation for ER Diagram, Mapping Constraints, Keys, Super Key, Candidate Key, Primary Key
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info("Notebook Enhancement Engine ready.")
    yield


app = FastAPI(
    title="Notebook Course Enhancement API",
    description="Intelligent Syllabus Analyzer, Adaptive Topic Planner, Visual Engine, RAG-Titan & MkDocs Material",
    version="3.0.0",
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
    course_info: str = Field(default="", max_length=200)
    subject: str = Field(default="Database Management System", max_length=200)


class TitlePayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)


class NotesSavePayload(BaseModel):
    markdown_notes: str


class ManualSyllabusPayload(BaseModel):
    subject: str = Field(..., min_length=1, max_length=200)
    raw_text: str = Field(..., min_length=1)


class LlmSettingsPayload(BaseModel):
    provider: str = Field(default="ollama", pattern="^(ollama|groq)$")
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"
    groq_model: str = "llama-3.3-70b-versatile"
    groq_api_key: str = ""


def _resolve_llm(
    provider_override: str | None = None,
    model_override: str | None = None,
) -> LLMProvider:
    with get_conn() as conn:
        cfg = get_llm_settings(conn)
    return create_llm_provider(
        provider_override or cfg["provider"],
        model_override=model_override,
        ollama_base_url=cfg["ollama_base_url"],
        ollama_model=cfg["ollama_model"],
        groq_api_key=cfg["groq_api_key"],
        groq_model=cfg["groq_model"],
    )


def _store_rag_material(
    notebook_id: int,
    *,
    filename: str,
    doc_type: str,
    raw_text: str,
) -> None:
    chunks = rag_engine.chunk_document(raw_text, source=filename, doc_type=doc_type)
    with get_conn() as conn:
        if doc_type == "syllabus":
            conn.execute(
                "DELETE FROM course_materials WHERE notebook_id = ? AND doc_type = 'syllabus'",
                (notebook_id,),
            )
        conn.execute(
            """
            INSERT INTO course_materials (notebook_id, filename, doc_type, raw_text, chunks_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (notebook_id, filename, doc_type, raw_text, json.dumps(chunks)),
        )


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Notebook Course Enhancement API",
        "status": "ok",
        "docs": "/docs",
        "frontend": "http://localhost:5173",
    }


@app.get("/api/health")
async def health(model: str | None = Query(default=None)) -> dict[str, Any]:
    with get_conn() as conn:
        cfg = get_llm_settings(conn)
    ollama = await check_ollama(model_override=model or cfg["ollama_model"])
    llm = _resolve_llm(model_override=model)
    active_health = await llm.health_check()
    return {
        "status": "ok",
        "ollama": ollama,
        "active_provider": cfg["provider"],
        "llm": active_health,
        "rag_engine": rag_engine.backend_mode,
    }


@app.get("/api/settings/llm")
async def api_get_llm_settings() -> dict[str, Any]:
    with get_conn() as conn:
        cfg = get_llm_settings(conn)
    llm = _resolve_llm()
    health_info = await llm.health_check()
    return {
        "provider": cfg["provider"],
        "ollama_base_url": cfg["ollama_base_url"],
        "ollama_model": cfg["ollama_model"],
        "groq_model": cfg["groq_model"],
        "groq_api_key_configured": bool(cfg["groq_api_key"]),
        "health": health_info,
    }


@app.put("/api/settings/llm")
async def api_update_llm_settings(payload: LlmSettingsPayload) -> dict[str, Any]:
    with get_conn() as conn:
        save_llm_settings(
            conn,
            provider=payload.provider,
            ollama_base_url=payload.ollama_base_url,
            ollama_model=payload.ollama_model,
            groq_model=payload.groq_model,
            groq_api_key=payload.groq_api_key,
        )
    return await api_get_llm_settings()


@app.get("/api/notebooks")
def api_list_notebooks() -> list[dict[str, Any]]:
    with get_conn() as conn:
        return list_notebooks(conn)


@app.post("/api/notebooks", status_code=201)
def api_create_notebook(payload: NotebookCreate) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO notebooks (name, semester, course_info, subject) VALUES (?, ?, ?, ?)",
            (
                payload.name.strip(),
                payload.semester.strip(),
                payload.course_info.strip(),
                payload.subject.strip(),
            ),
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
    provider: str | None = Query(default=None),
    model: str | None = Query(default=None),
    enrich: bool = Query(default=False),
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
        semester = nb["semester"]
        course_info = nb.get("course_info", "")

    logger.info("[UPLOAD] Notebook #%d received '%s' (%d bytes)", notebook_id, filename, len(content))

    if is_image_filename(filename):
        source_type = "IMAGE"
        raw_text = extract_text_from_image_ocr(filename, content)
        if not raw_text:
            llm = _resolve_llm(provider_override="ollama", model_override=model)
            if isinstance(llm, OllamaProvider):
                vision_res = await llm.generate_with_image(
                    (
                        "Extract subject, unit titles, and grouped topics from this syllabus image.\n"
                        'Return ONLY JSON: {"subject": "...", "units": [{"title": "Unit 1: ...", "topics": [{"title": "...", "subtopics": ["..."]}]}]}'
                    ),
                    content,
                )
                raw_text = vision_res.text
    else:
        source_type = Path(filename).suffix.lstrip(".").upper() or "PDF"
        raw_text = extract_text_from_document(filename, content)

    llm_for_analysis = _resolve_llm(provider_override=provider, model_override=model) if enrich else None
    analysis = await analyze_syllabus(
        raw_text,
        subject=default_subject,
        semester=semester,
        course_info=course_info,
        llm=llm_for_analysis,
        enrich_with_llm=enrich,
    )

    _store_rag_material(
        notebook_id,
        filename=filename,
        doc_type="syllabus",
        raw_text=raw_text,
    )

    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=analysis.subject,
            source_filename=filename,
            source_type=source_type,
            units_data=[u.model_dump() for u in analysis.units],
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
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")

    analysis = await analyze_syllabus(
        SAMPLE_UNIT1_DBMS,
        subject="Database Management System",
        semester=nb["semester"],
        course_info=nb.get("course_info", ""),
        enrich_with_llm=False,
    )
    _store_rag_material(
        notebook_id,
        filename="AKTU_DBMS_Unit1_Sample.pdf",
        doc_type="syllabus",
        raw_text=SAMPLE_UNIT1_DBMS,
    )

    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=analysis.subject,
            source_filename="AKTU_DBMS_Unit1_Sample.pdf",
            source_type="SAMPLE",
            units_data=[u.model_dump() for u in analysis.units],
        )
        assert updated is not None

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, updated)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


@app.post("/api/notebooks/{notebook_id}/syllabus/manual")
async def api_manual_syllabus(notebook_id: int, payload: ManualSyllabusPayload) -> dict[str, Any]:
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")

    analysis = await analyze_syllabus(
        payload.raw_text,
        subject=payload.subject.strip(),
        semester=nb["semester"],
        course_info=nb.get("course_info", ""),
        enrich_with_llm=False,
    )
    _store_rag_material(
        notebook_id,
        filename="Manual_Outline.txt",
        doc_type="syllabus",
        raw_text=payload.raw_text,
    )

    with get_conn() as conn:
        updated = replace_notebook_structure(
            conn,
            notebook_id,
            subject=analysis.subject,
            source_filename="Manual_Outline.txt",
            source_type="MANUAL",
            units_data=[u.model_dump() for u in analysis.units],
        )
        assert updated is not None

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, updated)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, notebook_id))
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


@app.post("/api/notebooks/{notebook_id}/materials/upload")
async def api_upload_course_material(
    notebook_id: int,
    doc_type: str = Query(default="reference", pattern="^(reference|student_notes)$"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    filename = Path(file.filename or "material.txt").name
    if not is_supported_filename(filename):
        raise HTTPException(status_code=400, detail="Upload PDF, DOCX, TXT, or Image.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")

    if is_image_filename(filename):
        raw_text = extract_text_from_image_ocr(filename, content)
    else:
        raw_text = extract_text_from_document(filename, content)

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract readable text from file.")

    _store_rag_material(notebook_id, filename=filename, doc_type=doc_type, raw_text=raw_text)
    logger.info("[RAG-TITAN] Indexed %s '%s' (%d chars)", doc_type, filename, len(raw_text))

    with get_conn() as conn:
        return serialize_notebook(conn, notebook_id)  # type: ignore[return-value]


@app.delete("/api/notebooks/{notebook_id}/materials/{material_id}")
def api_delete_course_material(notebook_id: int, material_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM course_materials WHERE id = ? AND notebook_id = ?",
            (material_id, notebook_id),
        )
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        return nb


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


@app.get("/api/topics/{topic_id}/debug")
def api_get_topic_debug(topic_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        return {
            "topic_id": row["id"],
            "title": row["title"],
            "model_used": row["model_used"],
            "terminology": json.loads(row["terminology"] or "[]"),
            "prerequisites": json.loads(row["prerequisites"] or "[]"),
            "relationships": json.loads(row["relationships"] or "[]"),
            "plan": json.loads(row["plan_json"] or "{}"),
            "evaluation": json.loads(row["evaluation_json"] or "{}"),
        }


@app.put("/api/topics/{topic_id}/notes")
async def api_save_topic_notes(topic_id: int, payload: NotesSavePayload) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, t.title, u.notebook_id
            FROM topics t JOIN units u ON t.unit_id = u.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        cleaned = clean_markdown_output(payload.markdown_notes, topic_title=row["title"])
        conn.execute(
            "UPDATE topics SET markdown_notes = ?, updated_at = datetime('now') WHERE id = ?",
            (cleaned, topic_id),
        )
        nb = serialize_notebook(conn, row["notebook_id"])
        assert nb is not None

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, nb)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, nb["id"]))
        return serialize_notebook(conn, nb["id"])  # type: ignore[return-value]


def _load_json_list(raw: str) -> list[str]:
    try:
        val = json.loads(raw or "[]")
        return [str(x) for x in val] if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


@app.post("/api/topics/{topic_id}/generate")
async def api_generate_single_topic(
    topic_id: int,
    provider: str | None = Query(default=None),
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.*, u.title AS unit_title,
                   n.id AS notebook_id, n.subject AS subject_title, n.name AS notebook_name,
                   n.semester AS semester, n.course_info AS course_info
            FROM topics t
            JOIN units u ON t.unit_id = u.id
            JOIN notebooks n ON u.notebook_id = n.id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Topic not found.")
        rag_chunks = get_notebook_rag_chunks(conn, row["notebook_id"])

    llm = _resolve_llm(provider_override=provider, model_override=model)
    result = await run_topic_enhancement_pipeline(
        subject=row["subject_title"] or row["notebook_name"],
        semester=row["semester"],
        course_info=row["course_info"] or "",
        unit_title=row["unit_title"],
        topic_title=row["title"],
        subtopics=_load_json_list(row["subtopics"]),
        terminology=_load_json_list(row["terminology"]),
        prerequisites=_load_json_list(row["prerequisites"]),
        relationships=_load_json_list(row["relationships"]),
        course_documents=rag_chunks,
        llm=llm,
    )

    with get_conn() as conn:
        conn.execute(
            """
            UPDATE topics
            SET markdown_notes = ?, model_used = ?, plan_json = ?, evaluation_json = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                result["markdown"],
                result["model_used"],
                json.dumps(result["plan"]),
                json.dumps(result["evaluation"]),
                topic_id,
            ),
        )
        nb = serialize_notebook(conn, row["notebook_id"])
        assert nb is not None

    docs_url = await anyio.to_thread.run_sync(build_mkdocs_site, nb)
    with get_conn() as conn:
        conn.execute("UPDATE notebooks SET docs_url = ? WHERE id = ?", (docs_url, nb["id"]))
        return serialize_notebook(conn, nb["id"])  # type: ignore[return-value]


@app.post("/api/notebooks/{notebook_id}/build-docs")
async def api_build_notebook_docs(
    notebook_id: int,
    unit_id: int | None = Query(default=None),
    force: bool = Query(default=False),
    provider: str | None = Query(default=None),
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    with get_conn() as conn:
        nb = serialize_notebook(conn, notebook_id)
        if nb is None:
            raise HTTPException(status_code=404, detail="Notebook not found.")
        rag_chunks = get_notebook_rag_chunks(conn, notebook_id)

    pending: list[tuple[str, dict[str, Any]]] = []
    for unit in nb["units"]:
        if unit_id is not None and unit["id"] != unit_id:
            continue
        for topic in unit["topics"]:
            if force or not (topic.get("markdown_notes") or "").strip():
                pending.append((unit["title"], topic))

    total = len(pending)
    llm = _resolve_llm(provider_override=provider, model_override=model)
    logger.info(
        "[BUILD-DOCS] Notebook #%s: enhancing %d topic(s) via %s:%s...",
        notebook_id,
        total,
        llm.name,
        llm.model,
    )

    for idx, (unit_title, topic) in enumerate(pending, start=1):
        logger.info("[BUILD-DOCS] Topic %d/%d: %s", idx, total, topic["title"])
        result = await run_topic_enhancement_pipeline(
            subject=nb["subject"] or nb["name"],
            semester=nb["semester"],
            course_info=nb.get("course_info", ""),
            unit_title=unit_title,
            topic_title=topic["title"],
            subtopics=topic.get("subtopics") or [],
            terminology=topic.get("terminology") or [],
            prerequisites=topic.get("prerequisites") or [],
            relationships=topic.get("relationships") or [],
            course_documents=rag_chunks,
            llm=llm,
        )

        with get_conn() as conn:
            conn.execute(
                """
                UPDATE topics
                SET markdown_notes = ?, model_used = ?, plan_json = ?, evaluation_json = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (
                    result["markdown"],
                    result["model_used"],
                    json.dumps(result["plan"]),
                    json.dumps(result["evaluation"]),
                    topic["id"],
                ),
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
