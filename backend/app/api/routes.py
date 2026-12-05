from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ai_engine.syllabus.parser import parse_syllabus_structure
from notes_engine.rendering.compiler import build_mkdocs_manifest
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.entities import (
    ActivityLog,
    Notebook,
    PyqItem,
    Subject,
    Topic,
    Unit,
)
from backend.app.schemas.api import (
    ManualSyllabusRequest,
    NotebookCreate,
    NotebookUpdate,
    ProviderSettingUpdate,
    PyqCreateRequest,
    SectionRegenerateRequest,
    SubjectCreate,
    TitleUpdate,
    TopicCreate,
    TopicNotesSaveRequest,
    UnitCreate,
)
from backend.app.services.notebook_service import (
    SAMPLE_AKTU_DBMS_TEXT,
    apply_parsed_structure,
    build_llm_from_settings,
    generate_notes_for_topic,
    generate_topic_practice,
    generate_topic_revision,
    get_notebook_full,
    get_or_create_provider_setting,
    ingest_pyq_document,
    ingest_syllabus_document,
    record_activity,
    regenerate_topic_section,
    save_topic_sections,
    serialize_notebook,
    solve_pyq_item,
)

router = APIRouter(prefix="/api")

ALLOWED_SYLLABUS_EXT = (".pdf", ".docx", ".txt")


def _require_notebook(db: Session, notebook_id: int) -> Notebook:
    nb = get_notebook_full(db, notebook_id)
    if nb is None:
        raise HTTPException(status_code=404, detail="Notebook not found.")
    return nb


def _require_topic_in_notebook(db: Session, notebook_id: int, topic_id: int) -> Topic:
    topic = db.get(Topic, topic_id)
    if topic is None or topic.unit.subject.notebook_id != notebook_id:
        raise HTTPException(status_code=404, detail="Topic not found in notebook.")
    return topic


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "notebook-backend"}


@router.get("/notebooks")
def list_notebooks(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    stmt = (
        select(Notebook)
        .options(
            selectinload(Notebook.syllabi),
            selectinload(Notebook.pyqs),
            selectinload(Notebook.subjects)
            .selectinload(Subject.units)
            .selectinload(Unit.topics),
        )
        .order_by(Notebook.updated_at.desc())
    )
    rows = db.execute(stmt).scalars().all()
    return [serialize_notebook(nb) for nb in rows]


@router.post("/notebooks", status_code=201)
def create_notebook(
    payload: NotebookCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = Notebook(
        name=payload.name.strip(),
        track=payload.track.strip(),
        description=payload.description.strip(),
    )
    db.add(nb)
    db.flush()

    if payload.initial_subject.strip():
        db.add(Subject(notebook_id=nb.id, title=payload.initial_subject.strip(), sort_order=0))

    record_activity(db, nb.id, "notebook_created", f"Created notebook '{nb.name}'")
    db.commit()
    return serialize_notebook(_require_notebook(db, nb.id))


@router.get("/notebooks/{notebook_id}")
def get_notebook(notebook_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.get("/notebooks/{notebook_id}/export/mkdocs")
def export_mkdocs_bundle(notebook_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    serialized = serialize_notebook(_require_notebook(db, notebook_id))
    return build_mkdocs_manifest(serialized)


@router.patch("/notebooks/{notebook_id}")
def update_notebook(
    notebook_id: int,
    payload: NotebookUpdate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    if payload.name is not None:
        nb.name = payload.name.strip()
    if payload.track is not None:
        nb.track = payload.track.strip()
    if payload.description is not None:
        nb.description = payload.description.strip()
    record_activity(db, nb.id, "notebook_updated", f"Updated notebook '{nb.name}'")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.delete("/notebooks/{notebook_id}")
def delete_notebook(notebook_id: int, db: Session = Depends(get_db)) -> dict[str, bool]:
    nb = _require_notebook(db, notebook_id)
    db.delete(nb)
    db.commit()
    return {"deleted": True}


@router.post("/notebooks/{notebook_id}/syllabus/upload")
async def upload_syllabus(
    notebook_id: int,
    file: UploadFile = File(...),
    default_subject: str = "Database Management System",
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    filename = file.filename or "syllabus.txt"
    if not filename.lower().endswith(ALLOWED_SYLLABUS_EXT):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload PDF, DOCX, or TXT.",
        )
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    return ingest_syllabus_document(
        db,
        nb,
        filename=filename,
        content=content,
        default_subject=default_subject,
    )


@router.post("/notebooks/{notebook_id}/syllabus/sample")
def load_sample_syllabus(notebook_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    return ingest_syllabus_document(
        db,
        nb,
        filename="AKTU_BTech_3rdYear_DBMS_Syllabus.txt",
        content=SAMPLE_AKTU_DBMS_TEXT.encode("utf-8"),
        default_subject="Database Management System",
    )


@router.post("/notebooks/{notebook_id}/syllabus/manual")
def create_manual_syllabus(
    notebook_id: int,
    payload: ManualSyllabusRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    return ingest_syllabus_document(
        db,
        nb,
        filename="Manual_Syllabus.txt",
        content=f"Subject: {payload.subject_title.strip()}\n\n{payload.raw_text}".encode("utf-8"),
        default_subject=payload.subject_title.strip(),
    )


@router.post("/notebooks/{notebook_id}/syllabus/regenerate")
def regenerate_syllabus_structure(
    notebook_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    if not nb.syllabi:
        raise HTTPException(status_code=400, detail="No syllabus uploaded yet to regenerate.")
    latest = nb.syllabi[-1]
    default_subj = nb.subjects[0].title if nb.subjects else "Subject"
    parsed = parse_syllabus_structure(latest.raw_text, default_subject=default_subj)
    latest.warnings_json = json.dumps(parsed.get("warnings", []))
    apply_parsed_structure(db, nb, parsed)
    record_activity(db, nb.id, "syllabus_regenerated", "Regenerated syllabus hierarchy")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


# Hierarchy Editing Endpoints (PRD 4.1)
@router.post("/notebooks/{notebook_id}/subjects")
def add_subject(
    notebook_id: int,
    payload: SubjectCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    db.add(Subject(notebook_id=nb.id, title=payload.title.strip(), sort_order=len(nb.subjects)))
    record_activity(db, nb.id, "subject_added", f"Added subject '{payload.title.strip()}'")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.post("/notebooks/{notebook_id}/subjects/{subject_id}/units")
def add_unit(
    notebook_id: int,
    subject_id: int,
    payload: UnitCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    subj = db.get(Subject, subject_id)
    if subj is None or subj.notebook_id != nb.id:
        raise HTTPException(status_code=404, detail="Subject not found.")
    db.add(Unit(subject_id=subj.id, title=payload.title.strip(), sort_order=len(subj.units)))
    record_activity(db, nb.id, "unit_added", f"Added unit '{payload.title.strip()}'")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.post("/notebooks/{notebook_id}/units/{unit_id}/topics")
def add_topic(
    notebook_id: int,
    unit_id: int,
    payload: TopicCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    unit = db.get(Unit, unit_id)
    if unit is None or unit.subject.notebook_id != nb.id:
        raise HTTPException(status_code=404, detail="Unit not found.")
    db.add(Topic(unit_id=unit.id, title=payload.title.strip(), sort_order=len(unit.topics)))
    record_activity(db, nb.id, "topic_added", f"Added topic '{payload.title.strip()}'")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.patch("/notebooks/{notebook_id}/topics/{topic_id}")
def rename_topic(
    notebook_id: int,
    topic_id: int,
    payload: TitleUpdate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    topic.title = payload.title.strip()
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.delete("/notebooks/{notebook_id}/topics/{topic_id}")
def delete_topic(
    notebook_id: int,
    topic_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    db.delete(topic)
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.delete("/notebooks/{notebook_id}/units/{unit_id}")
def delete_unit(
    notebook_id: int,
    unit_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    unit = db.get(Unit, unit_id)
    if unit is None or unit.subject.notebook_id != nb.id:
        raise HTTPException(status_code=404, detail="Unit not found.")
    db.delete(unit)
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


# Notes Generation, Editing & Section Regeneration (PRD 4.3, 4.8)
@router.post("/notebooks/{notebook_id}/topics/{topic_id}/notes/generate")
async def generate_notes(
    notebook_id: int,
    topic_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    return await generate_notes_for_topic(db, nb, topic)


@router.put("/notebooks/{notebook_id}/topics/{topic_id}/notes")
def save_notes(
    notebook_id: int,
    topic_id: int,
    payload: TopicNotesSaveRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    sections = [s.model_dump() for s in payload.sections]
    return save_topic_sections(db, nb, topic, sections)


@router.post("/notebooks/{notebook_id}/topics/{topic_id}/notes/sections/{section_key}/regenerate")
async def regenerate_section(
    notebook_id: int,
    topic_id: int,
    section_key: str,
    payload: SectionRegenerateRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    return await regenerate_topic_section(
        db,
        nb,
        topic,
        section_key=section_key,
        action=payload.action,
    )


# Practice & Revision (PRD 4.6, 4.7)
@router.post("/notebooks/{notebook_id}/topics/{topic_id}/practice/generate")
async def create_practice(
    notebook_id: int,
    topic_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    return await generate_topic_practice(db, nb, topic)


@router.post("/notebooks/{notebook_id}/topics/{topic_id}/revision/generate")
async def create_revision(
    notebook_id: int,
    topic_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    topic = _require_topic_in_notebook(db, notebook_id, topic_id)
    return await generate_topic_revision(db, nb, topic)


# PYQs (PRD 4.5)
@router.post("/notebooks/{notebook_id}/pyqs/upload")
async def upload_pyqs(
    notebook_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    filename = file.filename or "pyqs.txt"
    if not filename.lower().endswith(ALLOWED_SYLLABUS_EXT):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload PDF, DOCX, or TXT.",
        )
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PYQ file is empty.")
    return ingest_pyq_document(db, nb, filename=filename, content=content)


@router.post("/notebooks/{notebook_id}/pyqs")
def add_pyq_manual(
    notebook_id: int,
    payload: PyqCreateRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    nb = _require_notebook(db, notebook_id)
    db.add(
        PyqItem(
            notebook_id=nb.id,
            topic_id=payload.topic_id,
            question=payload.question.strip(),
            year=payload.year.strip(),
            marks=payload.marks,
            source_type="uploaded_pyq",
            filename="Manual Entry",
        )
    )
    record_activity(db, nb.id, "pyq_added", "Added PYQ item manually")
    db.commit()
    return serialize_notebook(_require_notebook(db, notebook_id))


@router.post("/pyqs/{pyq_id}/solve")
async def solve_pyq(pyq_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    pyq = db.get(PyqItem, pyq_id)
    if pyq is None:
        raise HTTPException(status_code=404, detail="PYQ not found.")
    return await solve_pyq_item(db, pyq)


# Search, Activity, and Provider Settings (PRD 5.2, 7, 9)
@router.get("/search")
def search_notebooks(
    q: str = Query(default="", min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    term = q.strip().lower()
    notebooks = db.execute(
        select(Notebook).options(
            selectinload(Notebook.subjects)
            .selectinload(Subject.units)
            .selectinload(Unit.topics)
        )
    ).scalars().all()

    matches: list[dict[str, Any]] = []
    for nb in notebooks:
        for subj in nb.subjects:
            for unit in subj.units:
                for topic in unit.topics:
                    haystack = f"{nb.name} {subj.title} {unit.title} {topic.title} {topic.markdown_content}".lower()
                    if term in haystack:
                        matches.append(
                            {
                                "notebook_id": nb.id,
                                "notebook_name": nb.name,
                                "subject_title": subj.title,
                                "unit_title": unit.title,
                                "topic_id": topic.id,
                                "topic_title": topic.title,
                                "note_status": topic.note_status,
                            }
                        )
    return {"query": q, "results": matches[:30]}


@router.get("/activity")
def get_recent_activity(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.execute(
        select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(30)
    ).scalars().all()
    return [
        {
            "id": row.id,
            "notebook_id": row.notebook_id,
            "action": row.action,
            "detail": row.detail,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


@router.get("/settings/llm")
async def get_llm_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_or_create_provider_setting(db)
    llm = build_llm_from_settings(db)
    status = await llm.health_check()
    return {
        "provider": cfg.provider,
        "ollama_base_url": cfg.ollama_base_url,
        "ollama_model": cfg.ollama_model,
        "groq_model": cfg.groq_model,
        "groq_api_key_configured": bool(cfg.groq_api_key or settings.groq_api_key),
        "health": status,
    }


@router.put("/settings/llm")
async def update_llm_settings(
    payload: ProviderSettingUpdate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cfg = get_or_create_provider_setting(db)
    cfg.provider = payload.provider
    cfg.ollama_base_url = payload.ollama_base_url.strip() or "http://localhost:11434"
    cfg.ollama_model = payload.ollama_model.strip() or "llama3.1:8b"
    cfg.groq_model = payload.groq_model.strip() or "llama-3.3-70b-versatile"
    if payload.groq_api_key.strip():
        cfg.groq_api_key = payload.groq_api_key.strip()
    db.commit()
    return await get_llm_settings(db)
