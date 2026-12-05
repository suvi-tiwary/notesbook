from __future__ import annotations

import re
from dataclasses import dataclass, field

VALID_MERMAID_HEADERS = (
    "flowchart",
    "graph",
    "sequencediagram",
    "classdiagram",
    "statediagram",
    "erdiagram",
    "mindmap",
)


@dataclass
class ValidationReport:
    valid: bool
    warnings: list[str] = field(default_factory=list)
    mermaid_blocks: int = 0


def validate_markdown(markdown: str) -> ValidationReport:
    """Validate Markdown structure and fenced Mermaid diagrams."""
    text = (markdown or "").strip()
    warnings: list[str] = []

    if not text:
        return ValidationReport(valid=False, warnings=["Generated Markdown is empty."])

    if not re.search(r"^#{1,3}\s+", text, flags=re.MULTILINE):
        warnings.append("No Markdown headings found.")

    fence_count = len(re.findall(r"^```", text, flags=re.MULTILINE))
    if fence_count % 2 != 0:
        warnings.append("Unbalanced fenced code block delimiters detected.")

    mermaid_blocks = re.findall(r"```mermaid\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    for idx, block in enumerate(mermaid_blocks, start=1):
        first_line = next(
            (ln.strip().lower() for ln in block.splitlines() if ln.strip() and not ln.strip().startswith("%%")),
            "",
        )
        if not first_line or not any(first_line.startswith(h) for h in VALID_MERMAID_HEADERS):
            warnings.append(f"Mermaid block #{idx} has an unrecognized diagram header.")

    return ValidationReport(
        valid=len(warnings) == 0,
        warnings=warnings,
        mermaid_blocks=len(mermaid_blocks),
    )
