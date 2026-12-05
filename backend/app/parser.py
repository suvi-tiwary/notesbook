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


def _split_topic_line(line: str) -> list[str]:
    cleaned = re.sub(r"^[\-\*•\d.)\s]+", "", line).strip()
    cleaned = re.sub(r"^topic\s*\d+\s*[:\-–]\s*", "", cleaned, flags=re.IGNORECASE).strip()
    if not cleaned:
        return []

    # Handle colon-prefixed group lines like "Data Models: Relational, Network, Hierarchical"
    if ":" in cleaned and cleaned.index(":") < 45 and cleaned.count(",") >= 1:
        prefix, rest = cleaned.split(":", 1)
        items = [p.strip(" .") for p in rest.split(",") if len(p.strip(" .")) >= 2]
        if items:
            return [f"{prefix.strip()} — {item}" for item in items]

    if ";" in cleaned:
        parts = [p.strip(" .") for p in cleaned.split(";")]
    elif cleaned.count(",") >= 1 and len(cleaned) < 220:
        parts = [p.strip(" .") for p in cleaned.split(",")]
    else:
        parts = [cleaned.rstrip(".")]
    return [p for p in parts if len(p) >= 2]


def parse_syllabus_text(raw_text: str, default_subject: str = "My Subject") -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        return {
            "subject": default_subject,
            "units": [
                {
                    "title": "Unit 1: Syllabus Topics",
                    "topics": [f"{default_subject} Introduction"],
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
                    topics = [
                        str(t).strip()
                        for t in (u.get("topics") or [])
                        if str(t).strip()
                    ]
                    if topics:
                        units.append({"title": u_title, "topics": topics})
                if units:
                    return {
                        "subject": str(data.get("subject") or default_subject).strip(),
                        "units": units,
                    }
        except json.JSONDecodeError:
            pass

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    subject = default_subject
    units: list[dict[str, Any]] = []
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
            current_unit = {"title": title, "topics": []}
            units.append(current_unit)
            continue

        if re.match(r"^(course\s+code|credits|l-t-p|hours|text\s+books|co\d+)\b", line, re.I):
            continue

        if current_unit is None:
            current_unit = {"title": "Unit 1: Extracted Topics", "topics": []}
            units.append(current_unit)

        for topic in _split_topic_line(line):
            if topic not in current_unit["topics"]:
                current_unit["topics"].append(topic)

    valid_units = [u for u in units if u["topics"]]
    if not valid_units:
        valid_units = [
            {
                "title": "Unit 1: Core Concepts",
                "topics": [f"{subject} Fundamentals"],
            }
        ]

    return {"subject": subject, "units": valid_units}
