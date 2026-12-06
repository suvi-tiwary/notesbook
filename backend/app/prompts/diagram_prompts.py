from __future__ import annotations


def build_visual_generation_prompt(
    *,
    subject: str,
    topic_title: str,
    category: str,
    visual_type: str,
    visual_purpose: str,
    notes_excerpt: str,
) -> str:
    return (
        f"You are designing a purposeful educational diagram for university study notes.\n"
        f"Subject: {subject} | Topic: {topic_title} ({category})\n"
        f"Planned Visual Type: {visual_type}\n"
        f"Purpose: {visual_purpose}\n"
        f"Content Context:\n{notes_excerpt[:1400]}\n\n"
        f"Rules:\n"
        f"1. Only produce a diagram if it genuinely helps explain relationships, architecture, flow, or steps. If unnecessary, set `needed: false`.\n"
        f"2. Prefer `flowchart TD` for layered architectures/hierarchies and compact `flowchart LR` (4 to 7 nodes max) for flows, or `erDiagram` / `sequenceDiagram` / `stateDiagram-v2`.\n"
        f"3. Keep every node label crisp and short (2 to 5 words max) so diagram text renders large and readable—never stuff whole sentences into a node.\n"
        f"4. In Mermaid `flowchart`, ALWAYS wrap node labels containing parentheses, slashes, colons, or spaces in double quotes, e.g. `A[\"External Level (Views)\"] --> B[\"Conceptual Schema\"]`.\n"
        f"5. Never use `end` as a bare lowercase node ID in Mermaid.\n"
        f"6. Provide a clear `title` and a 2-3 sentence `explanation` describing what the student should observe in the diagram.\n"
        f"7. Do NOT include ```mermaid backticks inside the `code` JSON string—provide pure Mermaid (or pure `<svg viewBox=\"0 0 720 320\" ...>...</svg>`) code.\n\n"
        f"Return ONLY valid JSON:\n"
        f'{{"needed": true, "format": "mermaid", "diagram_type": "{visual_type}", "title": "Meaningful Diagram Title", "code": "flowchart TD\\n    A[\\"Node 1\\"] --> B[\\"Node 2\\"]", "explanation": "Clear explanation of the diagram."}}'
    )
