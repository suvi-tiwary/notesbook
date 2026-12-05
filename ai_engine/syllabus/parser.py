from __future__ import annotations

import io
import re
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader

UNIT_PATTERN = re.compile(
    r"^(?:unit|module|chapter|section)\s*[-–:]?\s*([ivxlcdm]+|\d+)\s*[:\-–.]?\s*(.*)$",
    re.IGNORECASE,
)
SUBJECT_PATTERN = re.compile(
    r"^(?:subject|course(?:\s+name|\s+title)?)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"\b(20\d{2}|19\d{2})\b")
MARKS_PATTERN = re.compile(r"\b(\d{1,2})\s*(?:marks?|m)\b", re.IGNORECASE)


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract readable plain text from PDF, DOCX, or TXT bytes."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p)

    if lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(content))
        lines = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
        return "\n".join(lines)

    return content.decode("utf-8", errors="replace").strip()


def _split_topic_line(line: str) -> list[str]:
    """Split inline comma/semicolon-separated syllabus topics cleanly."""
    cleaned = re.sub(r"^[\-\*•\d.)\s]+", "", line).strip()
    if not cleaned:
        return []

    # If a line holds a compact list separated by semicolons or commas, split it
    if ";" in cleaned:
        parts = [p.strip(" .") for p in cleaned.split(";")]
    elif cleaned.count(",") >= 2 and len(cleaned) < 220:
        parts = [p.strip(" .") for p in cleaned.split(",")]
    else:
        parts = [cleaned.rstrip(".")]

    return [p for p in parts if len(p) >= 2]


def parse_syllabus_structure(
    raw_text: str,
    *,
    default_subject: str = "Database Management System",
) -> dict[str, Any]:
    """
    Extract Subject -> Unit -> Topic hierarchy from raw syllabus text.

    Preserves hierarchy and returns diagnostics if extraction fell back.
    """
    text = (raw_text or "").strip()
    if not text:
        return {
            "subjects": [
                {
                    "title": default_subject,
                    "units": [
                        {
                            "title": "Unit 1: Core Fundamentals",
                            "topics": [
                                {"title": "Introduction & Overview"},
                                {"title": "Key Concepts & Architecture"},
                            ],
                        }
                    ],
                }
            ],
            "warnings": ["Uploaded document contained no extractable text; initialized starter structure."],
        }

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    detected_subject = default_subject
    units: list[dict[str, Any]] = []
    current_unit: dict[str, Any] | None = None

    for line in lines:
        subj_match = SUBJECT_PATTERN.match(line)
        if subj_match:
            detected_subject = subj_match.group(1).strip()
            continue

        unit_match = UNIT_PATTERN.match(line)
        if unit_match:
            unit_num = unit_match.group(1).upper()
            unit_title_part = unit_match.group(2).strip(" :-–")
            unit_title = (
                f"Unit {unit_num}: {unit_title_part}"
                if unit_title_part
                else f"Unit {unit_num}"
            )
            current_unit = {"title": unit_title, "topics": []}
            units.append(current_unit)
            continue

        # Ignore metadata noise lines
        if re.match(r"^(course\s+code|credits|l-t-p|hours|text\s+books)\b", line, re.I):
            continue

        if current_unit is None:
            current_unit = {"title": "Unit 1: Core Concepts", "topics": []}
            units.append(current_unit)

        for topic_name in _split_topic_line(line):
            if len(current_unit["topics"]) < 16:
                current_unit["topics"].append({"title": topic_name})

    # Filter empty units and ensure each unit has at least one topic
    valid_units = [u for u in units if u["topics"]]
    warnings: list[str] = []

    if not valid_units:
        warnings.append("Could not detect clear unit headings; grouped topics under Unit 1.")
        fallback_topics = []
        for line in lines[:8]:
            for topic_name in _split_topic_line(line):
                fallback_topics.append({"title": topic_name})
        valid_units = [
            {
                "title": "Unit 1: Syllabus Overview",
                "topics": fallback_topics or [{"title": f"{detected_subject} Fundamentals"}],
            }
        ]

    return {
        "subjects": [
            {
                "title": detected_subject,
                "units": valid_units,
            }
        ],
        "warnings": warnings,
    }


def parse_pyq_questions(
    raw_text: str,
    topics: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Extract candidate PYQ questions from uploaded text and map them to topics.
    """
    lines = [line.strip() for line in (raw_text or "").splitlines() if line.strip()]
    questions: list[dict[str, Any]] = []

    buffer = ""
    for line in lines:
        starts_new = bool(
            re.match(r"^(?:q\.?\s*\d+[.)]?|\d+[.)]|\([a-z]\))\s+", line, re.IGNORECASE)
        )
        if starts_new and buffer:
            questions.append(buffer.strip())
            buffer = line
        else:
            buffer = f"{buffer} {line}".strip()
    if buffer:
        questions.append(buffer.strip())

    if not questions and raw_text.strip():
        questions = [s.strip() for s in re.split(r"(?<=[.?])\s+", raw_text.strip()) if len(s.strip()) > 15]

    mapped: list[dict[str, Any]] = []
    for raw_q in questions[:40]:
        cleaned_q = re.sub(r"^(?:q\.?\s*\d+[.)]?|\d+[.)])\s*", "", raw_q, flags=re.IGNORECASE).strip()
        if len(cleaned_q) < 10:
            continue

        year_match = YEAR_PATTERN.search(cleaned_q)
        marks_match = MARKS_PATTERN.search(cleaned_q)
        year = year_match.group(1) if year_match else "Previous Exam"
        marks = int(marks_match.group(1)) if marks_match else 10

        best_topic_id = topics[0]["id"] if topics else None
        best_score = 0
        q_words = set(re.findall(r"[a-z0-9]{3,}", cleaned_q.lower()))

        for topic in topics:
            t_words = set(re.findall(r"[a-z0-9]{3,}", topic["title"].lower()))
            overlap = len(q_words & t_words)
            if overlap > best_score:
                best_score = overlap
                best_topic_id = topic["id"]

        mapped.append(
            {
                "question": cleaned_q,
                "year": year,
                "marks": marks,
                "topic_id": best_topic_id,
                "source_type": "uploaded_pyq",
            }
        )

    return mapped
