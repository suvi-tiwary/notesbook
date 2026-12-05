from __future__ import annotations

import io
import json
import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader

logger = logging.getLogger("notebook.parser")

OCR_SCRIPT = Path(__file__).resolve().parent / "ocr.ps1"

UNIT_PATTERN = re.compile(
    r"^(?:unit|module|chapter|section)\s*[-–:]?\s*([ivxlcdm]+|\d+)\s*[:\-–.]?\s*(.*)$",
    re.IGNORECASE,
)
SUBJECT_PATTERN = re.compile(
    r"^(?:subject|course(?:\s+name|\s+title)?)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
DOC_EXTENSIONS = (".pdf", ".docx", ".txt")


def is_image_filename(filename: str) -> bool:
    return filename.lower().endswith(IMAGE_EXTENSIONS)


def is_supported_filename(filename: str) -> bool:
    return filename.lower().endswith(IMAGE_EXTENSIONS + DOC_EXTENSIONS)


def extract_text_from_document(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p)
    if lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(content))
        return "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
    return content.decode("utf-8", errors="replace").strip()


def extract_text_from_image_ocr(filename: str, content: bytes) -> str:
    """Extract text from screenshot images in ~1s using Windows built-in WinRT OCR."""
    if not OCR_SCRIPT.exists():
        return ""

    suffix = Path(filename).suffix or ".png"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(OCR_SCRIPT),
                "-ImagePath",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        extracted = (proc.stdout or "").strip()
        if extracted:
            logger.info("[OCR] Extracted %d chars from image '%s'", len(extracted), filename)
        else:
            logger.warning("[OCR] No text returned for '%s': %s", filename, (proc.stderr or "").strip())
        return extracted
    except Exception as exc:  # noqa: BLE001
        logger.warning("[OCR] Failed on '%s': %s", filename, exc)
        return ""
    finally:
        tmp_path.unlink(missing_ok=True)


def _merge_wrapped_lines(lines: list[str]) -> list[str]:
    """Rejoin lines that wrapped mid-phrase in PDFs or syllabus screenshots."""
    merged: list[str] = []
    for line in lines:
        if UNIT_PATTERN.match(line) or SUBJECT_PATTERN.match(line):
            merged.append(line)
            continue

        if merged and not UNIT_PATTERN.match(merged[-1]) and not SUBJECT_PATTERN.match(merged[-1]):
            prev = merged[-1]
            prev_ends_open = bool(
                re.search(r"(?:,|:|\band|\bof|\bthe|\bto|\bfor|\bin|\busing|\bwith|-)$", prev, re.I)
            )
            starts_continuation = bool(re.match(r"^[a-z(]", line))
            is_new_bullet = bool(re.match(r"^(?:[\-\*•]|\d+[.)]|topic\s*\d+)", line, re.I))
            if (prev_ends_open or starts_continuation) and not is_new_bullet:
                merged[-1] = f"{prev.rstrip()} {line.lstrip()}"
                continue

        merged.append(line)
    return merged


def _group_unit_topics(raw_lines: list[str], fallback_title: str) -> list[dict[str, Any]]:
    """
    Convert unit lines into concise main Topics with nested `subtopics`.

    This prevents exploding a syllabus unit into 15-20 tiny separate pages and puts
    every subtopic into the right-hand TOC of its main topic page.
    """
    topics: list[dict[str, Any]] = []
    loose_items: list[str] = []

    for line in raw_lines:
        cleaned = re.sub(r"^[\-\*•\d.)\s]+", "", line).strip()
        cleaned = re.sub(r"^topic\s*\d+\s*[:\-–]\s*", "", cleaned, flags=re.IGNORECASE).strip()
        if not cleaned:
            continue

        # Pattern: "Main Topic: subtopic 1, subtopic 2, subtopic 3"
        if ":" in cleaned and cleaned.index(":") < 55:
            main_part, sub_part = cleaned.split(":", 1)
            subs = [s.strip(" .") for s in re.split(r"[,;]", sub_part) if len(s.strip(" .")) >= 2]
            if subs:
                topics.append({"title": main_part.strip(), "subtopics": subs[:10]})
                continue

        # Split comma/semicolon lists into items
        if ";" in cleaned:
            parts = [p.strip(" .") for p in cleaned.split(";") if len(p.strip(" .")) >= 2]
        elif cleaned.count(",") >= 1:
            parts = [p.strip(" .") for p in cleaned.split(",") if len(p.strip(" .")) >= 2]
        else:
            parts = [cleaned.rstrip(".")]

        loose_items.extend(parts)

    # Deduplicate loose items while preserving order
    seen: set[str] = set()
    deduped_loose: list[str] = []
    for item in loose_items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            deduped_loose.append(item)

    if deduped_loose:
        # If there are many comma-separated items, group into clean chunks of ~4-5 subtopics
        if len(deduped_loose) <= 5 and not topics:
            for item in deduped_loose:
                topics.append({"title": item, "subtopics": []})
        else:
            chunk_size = 5
            for idx in range(0, len(deduped_loose), chunk_size):
                chunk = deduped_loose[idx : idx + chunk_size]
                group_title = chunk[0] if len(chunk) == 1 else f"{chunk[0]} & {chunk[1]}"
                if len(group_title) > 65:
                    group_title = chunk[0][:65]
                topics.append({"title": group_title, "subtopics": chunk})

    if not topics:
        topics.append({"title": fallback_title, "subtopics": []})

    return topics


def parse_syllabus_text(raw_text: str, default_subject: str = "My Subject") -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        return {
            "subject": default_subject,
            "units": [
                {
                    "title": "Unit 1: Syllabus Topics",
                    "topics": [{"title": f"{default_subject} Introduction", "subtopics": []}],
                }
            ],
        }

    # Check if LLM returned structured JSON
    json_match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if json_match:
        try:
            data = json.loads(json_match.group(0))
            if isinstance(data, dict) and isinstance(data.get("units"), list):
                units = []
                for u in data["units"]:
                    u_title = str(u.get("title") or "Unit 1").strip()
                    topics = []
                    for t in u.get("topics") or []:
                        if isinstance(t, dict) and t.get("title"):
                            topics.append(
                                {
                                    "title": str(t["title"]).strip(),
                                    "subtopics": [str(s).strip() for s in (t.get("subtopics") or []) if str(s).strip()],
                                }
                            )
                        elif str(t).strip():
                            topics.append({"title": str(t).strip(), "subtopics": []})
                    if topics:
                        units.append({"title": u_title, "topics": topics})
                if units:
                    return {
                        "subject": str(data.get("subject") or default_subject).strip(),
                        "units": units,
                    }
        except json.JSONDecodeError:
            pass

    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    lines = _merge_wrapped_lines(raw_lines)

    subject = default_subject
    unit_buckets: list[dict[str, Any]] = []
    current_unit: dict[str, Any] | None = None

    for line in lines:
        subj_match = SUBJECT_PATTERN.match(line)
        if subj_match:
            subject = subj_match.group(1).strip()
            continue

        unit_match = UNIT_PATTERN.match(line)
        if unit_match:
            num = unit_match.group(1).upper()
            rest = unit_match.group(2).strip(" :-–")
            title = f"Unit {num}: {rest}" if rest else f"Unit {num}"
            current_unit = {"title": title, "lines": []}
            unit_buckets.append(current_unit)
            continue

        if re.match(r"^(course\s+code|credits|l-t-p|hours|text\s+books|co\d+)\b", line, re.I):
            continue

        if current_unit is None:
            current_unit = {"title": "Unit 1: Syllabus Topics", "lines": []}
            unit_buckets.append(current_unit)

        current_unit["lines"].append(line)

    parsed_units = []
    for bucket in unit_buckets:
        if not bucket["lines"]:
            continue
        parsed_units.append(
            {
                "title": bucket["title"],
                "topics": _group_unit_topics(bucket["lines"], f"{subject} Fundamentals"),
            }
        )

    if not parsed_units:
        parsed_units = [
            {
                "title": "Unit 1: Core Concepts",
                "topics": [{"title": f"{subject} Fundamentals", "subtopics": []}],
            }
        ]

    return {"subject": subject, "units": parsed_units}
