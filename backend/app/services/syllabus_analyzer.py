from __future__ import annotations

import logging
import re
from typing import Any

from backend.app.llm.base import LLMProvider, extract_json_object
from backend.app.parser import parse_syllabus_text
from backend.app.prompts.syllabus_prompts import build_syllabus_enrichment_prompt
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.services.schemas import AnalyzedTopic, AnalyzedUnit, SyllabusAnalysis

logger = logging.getLogger("notebook.syllabus_analyzer")


def _extract_deterministic_terms(title: str, subtopics: list[str]) -> list[str]:
    candidates = [title, *subtopics]
    terms: list[str] = []
    for text in candidates:
        cleaned = re.sub(r"^(?:unit|topic)\s*\d+\s*[:\-–]\s*", "", text, flags=re.I).strip()
        for part in re.split(r"[,;/]|(?:\s+(?:vs|and)\s+)", cleaned, flags=re.I):
            item = part.strip(" .:-()")
            if len(item) >= 3 and item.lower() not in {t.lower() for t in terms}:
                terms.append(item)
    return terms[:8]


async def analyze_syllabus(
    raw_text: str,
    *,
    subject: str,
    semester: str = "Sem 5",
    course_info: str = "",
    llm: LLMProvider | None = None,
    enrich_with_llm: bool = True,
) -> SyllabusAnalysis:
    """
    Analyze syllabus text into Units, Topics, Subtopics, Terminology,
    Prerequisites, and Topic Relationships while preserving original syllabus scope.
    """
    base = parse_syllabus_text(raw_text, default_subject=subject)
    resolved_subject = base.get("subject") or subject
    analyzed_units: list[AnalyzedUnit] = []

    for raw_unit in base.get("units", []):
        unit_title = raw_unit["title"]
        raw_topics = raw_unit.get("topics", [])
        enriched_by_title: dict[str, dict[str, Any]] = {}

        if enrich_with_llm and llm is not None and raw_topics:
            topics_block = "\n".join(
                f"- {t['title']}"
                + (f" (subtopics: {', '.join(t.get('subtopics') or [])})" if t.get("subtopics") else "")
                for t in raw_topics
            )
            prompt = build_syllabus_enrichment_prompt(
                subject=resolved_subject,
                semester=semester,
                course_info=course_info,
                unit_title=unit_title,
                topics_block=topics_block,
            )
            sys_prompt = build_course_system_prompt(
                course_info=course_info,
                semester=semester,
                subject=resolved_subject,
                role="planner",
            )
            res = await llm.generate(
                prompt,
                system_prompt=sys_prompt,
                temperature=0.1,
                max_tokens=900,
                num_ctx=2048,
            )
            if res.ok:
                parsed_json = extract_json_object(res.text)
                if parsed_json and isinstance(parsed_json.get("topics"), list):
                    for item in parsed_json["topics"]:
                        if isinstance(item, dict) and item.get("title"):
                            enriched_by_title[str(item["title"]).strip().lower()] = item

        unit_topics: list[AnalyzedTopic] = []
        for idx, t in enumerate(raw_topics):
            t_title = t["title"]
            t_subs = list(t.get("subtopics") or [])
            match = enriched_by_title.get(t_title.lower(), {})

            terminology = [
                str(x).strip()
                for x in (match.get("terminology") or [])
                if str(x).strip()
            ] or _extract_deterministic_terms(t_title, t_subs)

            prerequisites = [
                str(x).strip()
                for x in (match.get("prerequisites") or [])
                if str(x).strip()
            ]
            if not prerequisites and idx > 0:
                prerequisites = [raw_topics[idx - 1]["title"]]

            relationships = [
                str(x).strip()
                for x in (match.get("relationships") or [])
                if str(x).strip()
            ]
            if not relationships and idx + 1 < len(raw_topics):
                relationships = [f"Provides foundation for {raw_topics[idx + 1]['title']}"]

            unit_topics.append(
                AnalyzedTopic(
                    title=t_title,
                    subtopics=t_subs,
                    terminology=terminology,
                    prerequisites=prerequisites,
                    relationships=relationships,
                )
            )

        analyzed_units.append(AnalyzedUnit(title=unit_title, topics=unit_topics))

    logger.info(
        "[ANALYZER] Subject='%s' | units=%d | topics=%d",
        resolved_subject,
        len(analyzed_units),
        sum(len(u.topics) for u in analyzed_units),
    )
    return SyllabusAnalysis(
        subject=resolved_subject,
        semester=semester,
        course_info=course_info,
        units=analyzed_units,
    )
