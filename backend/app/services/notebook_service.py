from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ai_engine.generation.notes_generator import (
    generate_practice_set,
    generate_pyq_solution,
    generate_revision_pack,
    generate_topic_notes,
    regenerate_single_section,
)
from ai_engine.llm.base import LLMProvider
from ai_engine.llm.factory import create_llm_provider
from ai_engine.rag.rag_titan_adapter import RagTitanAdapter, RetrievedChunk
from ai_engine.syllabus.parser import (
    extract_text_from_bytes,
    parse_pyq_questions,
    parse_syllabus_structure,
)
from backend.app.core.config import settings
from backend.app.models.entities import (
    ActivityLog,
    Notebook,
    ProviderSetting,
    PyqItem,
    Subject,
    SyllabusDocument,
    Topic,
    Unit,
)
from notes_engine.rendering.compiler import compile_topic_markdown, extract_toc
from notes_engine.validation.markdown_validator import validate_markdown

rag_adapter = RagTitanAdapter()

SAMPLE_AKTU_DBMS_TEXT = """Subject: Database Management System

Unit 1: Introduction to DBMS
Topic 1: Database Fundamentals
Topic 2: Database Architecture
Topic 3: Data Models
Topic 4: ER Model

Unit 2: Relational Data Model & SQL
Topic 1: Relational Algebra and Calculus
Topic 2: Keys and Integrity Constraints
Topic 3: SQL Queries and Views

Unit 3: Database Design & Normalization
Topic 1: Functional Dependencies
Topic 2: Normal Forms (1NF, 2NF, 3NF, BCNF)
Topic 3: Lossless Join and Dependency Preservation
"""


def _safe_json_loads(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw) if raw else default
    except json.JSONDecodeError:
        return default


def record_activity(db: Session, notebook_id: int, action: str, detail: str) -> None:
    db.add(ActivityLog(notebook_id=notebook_id, action=action, detail=detail[:300]))


def get_or_create_provider_setting(db: Session) -> ProviderSetting:
    row = db.get(ProviderSetting, 1)
    if row is None:
        row = ProviderSetting(
            id=1,
            provider=settings.notebook_llm_provider,
            ollama_base_url=settings.ollama_base_url,
            ollama_model=settings.ollama_model,
            groq_model=settings.groq_model,
            groq_api_key=settings.groq_api_key,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def build_llm_from_settings(db: Session) -> LLMProvider:
    cfg = get_or_create_provider_setting(db)
    return create_llm_provider(
        cfg.provider,
        ollama_base_url=cfg.ollama_base_url,
        ollama_model=cfg.ollama_model,
        groq_api_key=cfg.groq_api_key or settings.groq_api_key,
        groq_model=cfg.groq_model,
    )


def serialize_topic(topic: Topic) -> dict[str, Any]:
    sections = _safe_json_loads(topic.notes_json, [])
    practice = _safe_json_loads(topic.practice_json, {})
    revision = _safe_json_loads(topic.revision_json, {})
    return {
        "id": topic.id,
        "unit_id": topic.unit_id,
        "title": topic.title,
        "sort_order": topic.sort_order,
        "note_status": topic.note_status,
        "sections": sections,
        "toc": extract_toc(sections) if sections else [],
        "markdown_content": topic.markdown_content,
        "generation_mode": topic.generation_mode,
        "practice": practice,
        "revision": revision,
        "updated_at": topic.updated_at.isoformat() if topic.updated_at else None,
    }


def serialize_notebook(notebook: Notebook) -> dict[str, Any]:
    subjects_data = []
    total_topics = 0
    generated_topics = 0

    for subj in notebook.subjects:
        units_data = []
        for unit in subj.units:
            topics_data = [serialize_topic(t) for t in unit.topics]
            total_topics += len(topics_data)
            generated_topics += sum(
                1 for t in topics_data if t["note_status"] in ("generated", "edited")
            )
            units_data.append(
                {
                    "id": unit.id,
                    "subject_id": unit.subject_id,
                    "title": unit.title,
                    "sort_order": unit.sort_order,
                    "topics": topics_data,
                }
            )
        subjects_data.append(
            {
                "id": subj.id,
                "notebook_id": subj.notebook_id,
                "title": subj.title,
                "sort_order": subj.sort_order,
                "units": units_data,
            }
        )

    latest_syllabus = notebook.syllabi[-1] if notebook.syllabi else None

    # Count recurring PYQs (normalized question prefix)
    pyq_counts = Counter(p.question.strip().lower()[:80] for p in notebook.pyqs)

    return {
        "id": notebook.id,
        "name": notebook.name,
        "track": notebook.track,
        "description": notebook.description,
        "created_at": notebook.created_at.isoformat() if notebook.created_at else None,
        "updated_at": notebook.updated_at.isoformat() if notebook.updated_at else None,
        "stats": {
            "subjects": len(subjects_data),
            "units": sum(len(s["units"]) for s in subjects_data),
            "topics": total_topics,
            "generated_topics": generated_topics,
            "pyqs": len(notebook.pyqs),
        },
        "latest_syllabus": {
            "id": latest_syllabus.id,
            "filename": latest_syllabus.filename,
            "file_format": latest_syllabus.file_format,
            "size_bytes": latest_syllabus.size_bytes,
            "warnings": _safe_json_loads(latest_syllabus.warnings_json, []),
            "uploaded_at": latest_syllabus.uploaded_at.isoformat()
            if latest_syllabus.uploaded_at
            else None,
        }
        if latest_syllabus
        else None,
        "subjects": subjects_data,
        "pyqs": [
            {
                "id": p.id,
                "notebook_id": p.notebook_id,
                "topic_id": p.topic_id,
                "question": p.question,
                "solution": p.solution,
                "year": p.year,
                "marks": p.marks,
                "source_type": p.source_type,
                "filename": p.filename,
                "recurring_count": pyq_counts[p.question.strip().lower()[:80]],
            }
            for p in notebook.pyqs
        ],
    }


def get_notebook_full(db: Session, notebook_id: int) -> Notebook | None:
    stmt = (
        select(Notebook)
        .where(Notebook.id == notebook_id)
        .options(
            selectinload(Notebook.syllabi),
            selectinload(Notebook.pyqs),
            selectinload(Notebook.subjects)
            .selectinload(Subject.units)
            .selectinload(Unit.topics),
        )
    )
    return db.execute(stmt).scalar_one_or_none()


def apply_parsed_structure(
    db: Session,
    notebook: Notebook,
    structure: dict[str, Any],
) -> None:
    """Replace existing subjects/units/topics for a notebook with parsed hierarchy."""
    for existing_subject in list(notebook.subjects):
        db.delete(existing_subject)
    db.flush()

    for s_idx, subj_data in enumerate(structure.get("subjects", [])):
        subj = Subject(
            notebook_id=notebook.id,
            title=subj_data["title"],
            sort_order=s_idx,
        )
        db.add(subj)
        db.flush()
        for u_idx, unit_data in enumerate(subj_data.get("units", [])):
            unit = Unit(
                subject_id=subj.id,
                title=unit_data["title"],
                sort_order=u_idx,
            )
            db.add(unit)
            db.flush()
            for t_idx, topic_data in enumerate(unit_data.get("topics", [])):
                db.add(
                    Topic(
                        unit_id=unit.id,
                        title=topic_data["title"],
                        sort_order=t_idx,
                    )
                )


def ingest_syllabus_document(
    db: Session,
    notebook: Notebook,
    *,
    filename: str,
    content: bytes,
    default_subject: str,
) -> dict[str, Any]:
    ext = Path(filename).suffix.lower().lstrip(".") or "txt"
    raw_text = extract_text_from_bytes(filename, content)

    # Save file copy in storage/uploads/<notebook_id>/
    upload_dir = Path(settings.notebook_storage_dir) / "uploads" / str(notebook.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    (upload_dir / safe_name).write_bytes(content)

    parsed = parse_syllabus_structure(raw_text, default_subject=default_subject)
    doc = SyllabusDocument(
        notebook_id=notebook.id,
        filename=safe_name,
        file_format=ext.upper(),
        size_bytes=len(content),
        raw_text=raw_text,
        warnings_json=json.dumps(parsed.get("warnings", [])),
    )
    db.add(doc)
    apply_parsed_structure(db, notebook, parsed)
    record_activity(db, notebook.id, "syllabus_uploaded", f"Uploaded syllabus {safe_name}")
    db.commit()

    refreshed = get_notebook_full(db, notebook.id)
    return serialize_notebook(refreshed)  # type: ignore[arg-type]


def retrieve_topic_context(
    db: Session,
    notebook: Notebook,
    topic: Topic,
) -> list[RetrievedChunk]:
    """Retrieve grounded syllabus and PYQ chunks via RAG-Titan adapter."""
    docs: list[dict[str, Any]] = []
    for syl in notebook.syllabi:
        docs.extend(
            rag_adapter.chunk_document(
                syl.raw_text,
                source=syl.filename,
                doc_type="syllabus",
            )
        )
    for pyq in notebook.pyqs:
        docs.append(
            {
                "chunk_id": f"pyq-{pyq.id}",
                "source": pyq.filename or "Uploaded PYQ",
                "doc_type": "pyq",
                "text": f"PYQ ({pyq.year}, {pyq.marks} marks): {pyq.question}",
                "metadata": {"topic_id": pyq.topic_id},
            }
        )

    unit = topic.unit
    subject = unit.subject
    query = f"{subject.title} {unit.title} {topic.title}"
    return rag_adapter.retrieve(query=query, documents=docs, top_k=4)


async def generate_notes_for_topic(
    db: Session,
    notebook: Notebook,
    topic: Topic,
) -> dict[str, Any]:
    llm = build_llm_from_settings(db)
    chunks = retrieve_topic_context(db, notebook, topic)
    existing_sections = _safe_json_loads(topic.notes_json, [])

    result = await generate_topic_notes(
        topic_title=topic.title,
        unit_title=topic.unit.title,
        subject_title=topic.unit.subject.title,
        chunks=chunks,
        llm=llm,
        existing_sections=existing_sections,
    )

    topic.notes_json = json.dumps(result["sections"])
    topic.markdown_content = result["markdown"]
    topic.generation_mode = result["generation_mode"]
    topic.note_status = (
        "edited"
        if any(s.get("user_edited") for s in result["sections"])
        else "generated"
    )

    # Ensure revision summary exists alongside notes
    if not _safe_json_loads(topic.revision_json, {}):
        rev = await generate_revision_pack(
            topic_title=topic.title,
            unit_title=topic.unit.title,
            subject_title=topic.unit.subject.title,
        )
        topic.revision_json = json.dumps(rev)

    record_activity(db, notebook.id, "notes_generated", f"Generated notes for {topic.title}")
    db.commit()
    db.refresh(topic)
    return {
        "topic": serialize_topic(topic),
        "validation": result["validation"],
        "provider_note": result["provider_note"],
        "retrieved_chunks": result["retrieved_chunks"],
    }


def save_topic_sections(
    db: Session,
    notebook: Notebook,
    topic: Topic,
    sections: list[dict[str, Any]],
) -> dict[str, Any]:
    markdown = compile_topic_markdown(
        topic.title, topic.unit.subject.title, topic.unit.title, sections
    )
    validation = validate_markdown(markdown)

    topic.notes_json = json.dumps(sections)
    topic.markdown_content = markdown
    topic.note_status = "edited"
    record_activity(db, notebook.id, "notes_edited", f"Edited notes for {topic.title}")
    db.commit()
    db.refresh(topic)

    return {
        "topic": serialize_topic(topic),
        "validation": {
            "valid": validation.valid,
            "warnings": validation.warnings,
            "mermaid_blocks": validation.mermaid_blocks,
        },
    }


async def regenerate_topic_section(
    db: Session,
    notebook: Notebook,
    topic: Topic,
    *,
    section_key: str,
    action: str,
) -> dict[str, Any]:
    sections = _safe_json_loads(topic.notes_json, [])
    target = next((s for s in sections if s.get("key") == section_key), None)
    if target is None:
        return await generate_notes_for_topic(db, notebook, topic)

    llm = build_llm_from_settings(db)
    chunks = retrieve_topic_context(db, notebook, topic)
    regen = await regenerate_single_section(
        topic_title=topic.title,
        unit_title=topic.unit.title,
        subject_title=topic.unit.subject.title,
        section_key=section_key,
        action=action,
        current_content=target.get("content", ""),
        chunks=chunks,
        llm=llm,
    )

    updated_sections = []
    for sec in sections:
        if sec.get("key") == section_key:
            updated_sections.append(
                {
                    **sec,
                    "content": regen["content"],
                    "user_edited": False,
                }
            )
        else:
            updated_sections.append(sec)

    markdown = compile_topic_markdown(
        topic.title, topic.unit.subject.title, topic.unit.title, updated_sections
    )
    validation = validate_markdown(markdown)

    topic.notes_json = json.dumps(updated_sections)
    topic.markdown_content = markdown
    topic.generation_mode = regen["generation_mode"]
    record_activity(
        db,
        notebook.id,
        "section_regenerated",
        f"Regenerated {target.get('title', section_key)} ({action}) in {topic.title}",
    )
    db.commit()
    db.refresh(topic)

    return {
        "topic": serialize_topic(topic),
        "validation": {
            "valid": validation.valid,
            "warnings": validation.warnings,
            "mermaid_blocks": validation.mermaid_blocks,
        },
    }


async def generate_topic_practice(
    db: Session,
    notebook: Notebook,
    topic: Topic,
) -> dict[str, Any]:
    llm = build_llm_from_settings(db)
    chunks = retrieve_topic_context(db, notebook, topic)
    practice = await generate_practice_set(
        topic_title=topic.title,
        unit_title=topic.unit.title,
        subject_title=topic.unit.subject.title,
        chunks=chunks,
        llm=llm,
    )
    topic.practice_json = json.dumps(practice)
    record_activity(db, notebook.id, "practice_generated", f"Generated practice for {topic.title}")
    db.commit()
    db.refresh(topic)
    return serialize_topic(topic)


async def generate_topic_revision(
    db: Session,
    notebook: Notebook,
    topic: Topic,
) -> dict[str, Any]:
    revision = await generate_revision_pack(
        topic_title=topic.title,
        unit_title=topic.unit.title,
        subject_title=topic.unit.subject.title,
    )
    topic.revision_json = json.dumps(revision)
    record_activity(db, notebook.id, "revision_generated", f"Generated revision sheet for {topic.title}")
    db.commit()
    db.refresh(topic)
    return serialize_topic(topic)


def ingest_pyq_document(
    db: Session,
    notebook: Notebook,
    *,
    filename: str,
    content: bytes,
) -> dict[str, Any]:
    raw_text = extract_text_from_bytes(filename, content)
    topics = [
        {"id": t.id, "title": t.title}
        for subj in notebook.subjects
        for unit in subj.units
        for t in unit.topics
    ]
    extracted = parse_pyq_questions(raw_text, topics)
    for item in extracted:
        db.add(
            PyqItem(
                notebook_id=notebook.id,
                topic_id=item["topic_id"],
                question=item["question"],
                year=item["year"],
                marks=item["marks"],
                source_type="uploaded_pyq",
                filename=Path(filename).name,
            )
        )
    record_activity(
        db,
        notebook.id,
        "pyq_uploaded",
        f"Extracted {len(extracted)} PYQs from {Path(filename).name}",
    )
    db.commit()
    refreshed = get_notebook_full(db, notebook.id)
    return serialize_notebook(refreshed)  # type: ignore[arg-type]


async def solve_pyq_item(db: Session, pyq: PyqItem) -> dict[str, Any]:
    notebook = get_notebook_full(db, pyq.notebook_id)
    if notebook is None:
        return {"id": pyq.id, "solution": ""}

    topic = db.get(Topic, pyq.topic_id) if pyq.topic_id else None
    topic_title = topic.title if topic else "Core Concept"
    subject_title = topic.unit.subject.title if topic else (notebook.subjects[0].title if notebook.subjects else notebook.name)
    chunks = retrieve_topic_context(db, notebook, topic) if topic else []
    llm = build_llm_from_settings(db)

    solution = await generate_pyq_solution(
        question_text=pyq.question,
        topic_title=topic_title,
        subject_title=subject_title,
        chunks=chunks,
        llm=llm,
    )
    pyq.solution = solution
    record_activity(db, notebook.id, "pyq_solved", f"Generated solution for PYQ #{pyq.id}")
    db.commit()
    db.refresh(pyq)
    return {
        "id": pyq.id,
        "solution": pyq.solution,
    }
