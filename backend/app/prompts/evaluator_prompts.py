from __future__ import annotations


def build_quality_evaluator_prompt(
    *,
    subject: str,
    topic_title: str,
    subtopics: list[str],
    planned_headings: list[str],
    markdown_notes: str,
) -> str:
    return (
        f"You are an academic quality reviewer evaluating generated study notes for '{topic_title}' ({subject}).\n"
        f"Required Syllabus Subtopics: {', '.join(subtopics) if subtopics else topic_title}\n"
        f"Expected Planned Sections: {', '.join(planned_headings)}\n\n"
        f"Generated Notes:\n{markdown_notes[:5500]}\n\n"
        f"Score each dimension strictly from 0 to 10:\n"
        f"- `syllabus_coverage_score`: Are all syllabus subtopics covered accurately without drifting off-topic?\n"
        f"- `depth_score`: Does it explain WHY and HOW in university depth rather than shallow 1-line definitions?\n"
        f"- `technical_correctness_score`: Are all definitions, examples, formulas, and mechanisms factually right?\n"
        f"- `continuity_score`: Do sections flow logically?\n"
        f"- `example_relevance_score`: Are examples accurate, non-trivial, and well connected?\n\n"
        f"Also check:\n"
        f"- `critical_errors`: list any factual mistakes (empty list if none).\n"
        f"- `missing_topics`: list any syllabus subtopics missing or skipped.\n"
        f"- `shallow_sections`: list any section headings that feel rushed or superficial.\n"
        f"- `repetition_detected`: true/false.\n"
        f"- `improvement_actions`: concrete fixes needed if score < 7.5 or errors/missing topics exist.\n\n"
        f"Return ONLY valid JSON:\n"
        f"{{\n"
        f'  "syllabus_coverage_score": 8.5,\n'
        f'  "depth_score": 8.0,\n'
        f'  "technical_correctness_score": 9.0,\n'
        f'  "continuity_score": 8.5,\n'
        f'  "example_relevance_score": 8.0,\n'
        f'  "critical_errors": [],\n'
        f'  "missing_topics": [],\n'
        f'  "shallow_sections": [],\n'
        f'  "repetition_detected": false,\n'
        f'  "improvement_actions": [],\n'
        f'  "summary": "Brief assessment"\n'
        f"}}"
    )
