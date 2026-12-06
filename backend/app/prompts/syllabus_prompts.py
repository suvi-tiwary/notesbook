from __future__ import annotations


def build_syllabus_enrichment_prompt(
    *,
    subject: str,
    semester: str,
    course_info: str,
    unit_title: str,
    topics_block: str,
) -> str:
    return (
        f"You are an academic curriculum architect.\n"
        f"Course/University: {course_info or 'University Degree Course'} | Semester: {semester} | Subject: {subject}\n"
        f"Unit: {unit_title}\n\n"
        f"Extracted Topics & Subtopics (DO NOT add new topics or delete existing ones):\n"
        f"{topics_block}\n\n"
        f"For each existing topic above, identify:\n"
        f"1. `terminology`: 3-6 essential technical terms from the syllabus for that topic.\n"
        f"2. `prerequisites`: 1-3 prerequisite concepts a student should know first.\n"
        f"3. `relationships`: 1-2 short statements explaining how this topic connects to other topics in the unit/subject.\n\n"
        f"Return ONLY valid JSON matching:\n"
        f'{{"topics": [{{"title": "<exact topic title>", "terminology": ["..."], "prerequisites": ["..."], "relationships": ["..."]}}]}}'
    )
