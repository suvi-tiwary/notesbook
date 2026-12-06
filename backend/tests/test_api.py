from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path(__file__).resolve().parent / "test_notebook.db"
os.environ["NOTEBOOK_DB_PATH"] = str(TEST_DB)

from backend.app import main as app_main  # noqa: E402
from backend.app.db import init_db  # noqa: E402
from backend.app.llm.base import LLMProvider, LLMResult  # noqa: E402
from backend.app.ollama_service import clean_markdown_output  # noqa: E402
from backend.app.prompts import build_course_system_prompt  # noqa: E402
from backend.app.rag import RagTitanEngine  # noqa: E402
from backend.app.services.enhancement_pipeline import run_topic_enhancement_pipeline  # noqa: E402
from backend.app.services.quality_evaluator import evaluate_notes_quality  # noqa: E402
from backend.app.services.schemas import PlannedSection, TopicPlan  # noqa: E402
from backend.app.services.topic_planner import plan_topic_structure  # noqa: E402
from backend.app.services.visual_engine import (  # noqa: E402
    sanitize_mermaid_code,
    validate_mermaid_syntax,
    validate_svg_syntax,
)


class MockCourseLLM(LLMProvider):
    """Deterministic multi-stage mock LLM simulating planner, content, visual, and evaluator JSON."""

    name = "mock-llm"
    model = "gemma3:4b"

    async def health_check(self):
        return {"provider": self.name, "reachable": True, "model": self.model}

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.25,
        max_tokens: int = 2200,
        num_ctx: int = 4096,
    ) -> LLMResult:
        lower = prompt.lower()
        topic_match = re.search(r"topic:\s*([^\n|]+)", lower)
        topic_line = topic_match.group(1) if topic_match else lower

        # 1. Adaptive Topic Planner response
        if "designing the teaching blueprint" in lower:
            if "three-schema" in topic_line:
                payload = {
                    "topic_title": "Three-schema architecture",
                    "category": "architectural",
                    "learning_goal": "Understand external, conceptual, and internal schemas and how they enable data independence.",
                    "reasoning": "Architectural topic requiring layered component breakdown, visual schema stack, and logical vs physical independence.",
                    "key_terms_to_cover": ["External Level", "Conceptual Level", "Internal Level", "Logical Data Independence", "Physical Data Independence"],
                    "needs_visual": True,
                    "visual_type": "architecture",
                    "visual_purpose": "Show mapping across external views, conceptual schema, internal storage, and disk.",
                    "sections": [
                        {"heading": "Why Three-Schema Architecture Exists", "purpose": "Explain motivation for separating user views from storage.", "key_points": ["Complexity hiding", "Schema evolution"], "include_table": False, "include_code": False, "include_math": False},
                        {"heading": "External, Conceptual, and Internal Levels", "purpose": "Detail responsibilities of each level and mappings between them.", "key_points": ["External views", "Conceptual logical schema", "Internal physical storage"], "include_table": True, "include_code": False, "include_math": False},
                        {"heading": "Logical vs Physical Data Independence", "purpose": "Explain how mappings shield applications from schema changes.", "key_points": ["Logical independence", "Physical independence", "Real-world example"], "include_table": True, "include_code": False, "include_math": False},
                    ],
                }
            elif "sql joins" in topic_line:
                payload = {
                    "topic_title": "SQL Joins",
                    "category": "practical",
                    "learning_goal": "Combine normalized relational tables accurately using INNER, LEFT, RIGHT, and FULL joins.",
                    "reasoning": "Practical SQL topic requiring syntax, sample tables, executable queries, and output comparison.",
                    "key_terms_to_cover": ["INNER JOIN", "LEFT OUTER JOIN", "RIGHT OUTER JOIN", "Foreign Key", "Join Predicate"],
                    "needs_visual": True,
                    "visual_type": "flowchart",
                    "visual_purpose": "Show how matching vs unmatched rows flow through INNER and OUTER joins.",
                    "sections": [
                        {"heading": "Why Joins Are Needed in Normalized Databases", "purpose": "Explain why data lives across multiple tables and how joins recombine rows.", "key_points": ["Normalization split", "Join predicate"], "include_table": False, "include_code": False, "include_math": False},
                        {"heading": "Types of Joins & Syntax", "purpose": "Compare INNER, LEFT, RIGHT, and FULL joins.", "key_points": ["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL OUTER JOIN"], "include_table": True, "include_code": True, "include_math": False},
                        {"heading": "Sample Tables, Queries & Expected Outputs", "purpose": "Run concrete SQL examples on Students and Enrollments tables.", "key_points": ["Sample input rows", "SQL query", "Expected result table"], "include_table": True, "include_code": True, "include_math": False},
                    ],
                }
            elif "normalization" in topic_line:
                payload = {
                    "topic_title": "Normalization",
                    "category": "procedural",
                    "learning_goal": "Eliminate insertion, update, and deletion anomalies through 1NF, 2NF, 3NF, and BCNF.",
                    "reasoning": "Procedural decomposition topic requiring anomalies motivation, normal form rules, and step-by-step decomposition.",
                    "key_terms_to_cover": ["Update Anomaly", "Functional Dependency", "1NF", "2NF", "3NF", "BCNF"],
                    "needs_visual": True,
                    "visual_type": "flowchart",
                    "visual_purpose": "Illustrate progressive decomposition from unnormalized table to 1NF, 2NF, 3NF, and BCNF.",
                    "sections": [
                        {"heading": "Why Normalization Matters: Data Anomalies", "purpose": "Show insertion, update, and deletion anomalies with concrete table evidence.", "key_points": ["Redundancy", "Insertion/Update/Deletion anomalies"], "include_table": True, "include_code": False, "include_math": False},
                        {"heading": "Step-by-Step Normal Forms (1NF to BCNF)", "purpose": "Explain functional dependencies and each normal form rule clearly.", "key_points": ["1NF atomic values", "2NF partial dependency", "3NF transitive dependency", "BCNF determinant"], "include_table": True, "include_code": False, "include_math": True},
                        {"heading": "Worked Decomposition Example", "purpose": "Decompose an unnormalized table cleanly into lossless 3NF relations.", "key_points": ["Before decomposition", "After decomposition"], "include_table": True, "include_code": False, "include_math": False},
                    ],
                }
            elif "acid" in topic_line or "transaction" in topic_line:
                payload = {
                    "topic_title": "Transactions and ACID properties",
                    "category": "procedural",
                    "learning_goal": "Understand how Atomicity, Consistency, Isolation, and Durability protect concurrent database updates.",
                    "reasoning": "Conceptual and technical topic covering transaction states, ACID guarantees, and concurrency failure scenarios.",
                    "key_terms_to_cover": ["Transaction", "Atomicity", "Consistency", "Isolation", "Durability", "Commit & Rollback"],
                    "needs_visual": True,
                    "visual_type": "flowchart",
                    "visual_purpose": "Illustrate transaction lifecycle states (Active, Partially Committed, Committed, Failed, Aborted).",
                    "sections": [
                        {"heading": "What Is a Transaction and Why Do We Need It?", "purpose": "Motivate atomic multi-step operations using bank transfer failure scenarios.", "key_points": ["Logical unit of work", "Partial failure hazard"], "include_table": False, "include_code": True, "include_math": False},
                        {"heading": "Deep Dive into ACID Properties", "purpose": "Explain WHY and HOW Atomicity, Consistency, Isolation, and Durability work.", "key_points": ["Atomicity (UNDO/Rollback)", "Consistency (Invariants)", "Isolation (Locks/MVCC)", "Durability (WAL/Redo)"], "include_table": True, "include_code": False, "include_math": False},
                        {"heading": "Transaction States & Worked Transfer Trace", "purpose": "Trace commit vs abort paths step by step.", "key_points": ["State transitions", "Bank transfer example"], "include_table": False, "include_code": False, "include_math": False},
                    ],
                }
            else:
                payload = {
                    "topic_title": "Introduction to DBMS",
                    "category": "conceptual",
                    "learning_goal": "Understand what a DBMS is, why it replaced flat file systems, and its core abstractions.",
                    "reasoning": "Foundational conceptual topic requiring motivation, file-system comparison, core terms, and applications.",
                    "key_terms_to_cover": ["Database", "DBMS", "Data Redundancy", "Data Integrity", "Metadata", "Schema"],
                    "needs_visual": True,
                    "visual_type": "flowchart",
                    "visual_purpose": "Show how applications interact with DBMS engine, metadata catalog, and stored data.",
                    "sections": [
                        {"heading": "What Is a DBMS & Why File Systems Fall Short", "purpose": "Compare flat file systems vs DBMS across redundancy, integrity, and concurrency.", "key_points": ["File system drawbacks", "DBMS guarantees"], "include_table": True, "include_code": False, "include_math": False},
                        {"heading": "Core Terminology & Abstractions", "purpose": "Define database, schema, instance, metadata, and data dictionary with examples.", "key_points": ["Schema vs Instance", "Metadata and Catalog"], "include_table": False, "include_code": False, "include_math": False},
                        {"heading": "Real-World Applications & Advantages", "purpose": "Connect DBMS principles to banking, universities, and e-commerce.", "key_points": ["Concurrent access", "Security and recovery"], "include_table": False, "include_code": False, "include_math": False},
                    ],
                }
            return LLMResult(text=json.dumps(payload), provider=self.name, model=self.model)

        # 2. Visual diagram generator response
        if "purposeful educational diagram" in lower:
            if "three-schema" in lower:
                code = 'flowchart TD\n    A["External Level (User Views)"] --> B["Conceptual Level (Logical Schema)"]\n    B --> C["Internal Level (Physical Storage)"]\n    C --> D["Stored Database Files"]'
                title = "Three-Schema DBMS Architecture Stack"
            elif "sql joins" in topic_line:
                code = 'flowchart LR\n    A["Students Table"] --> C["Join Predicate (Students.id = Enrollments.student_id)"]\n    B["Enrollments Table"] --> C\n    C --> D["Matched Result Rows"]'
                title = "SQL Join Row-Matching Flow"
            elif "normalization" in topic_line:
                code = 'flowchart LR\n    A["1NF (Atomic Columns)"] --> B["2NF (No Partial Dependency)"]\n    B --> C["3NF (No Transitive Dependency)"]\n    C --> D["BCNF (Every Determinant Is Superkey)"]'
                title = "Progressive Normalization Pipeline"
            elif "acid" in topic_line or "transaction" in topic_line:
                code = 'flowchart LR\n    A["Active"] --> B["Partially Committed"]\n    B --> C["Committed"]\n    A --> D["Failed"]\n    B --> D\n    D --> E["Aborted (Rollback)"]'
                title = "Transaction Lifecycle State Transitions"
            else:
                code = 'flowchart LR\n    A["User Application"] --> B["DBMS Query & Storage Engine"]\n    B --> C["Metadata Catalog"]\n    B --> D["Structured Database Files"]'
                title = "DBMS Interaction Overview"

            return LLMResult(
                text=json.dumps(
                    {
                        "needed": True,
                        "format": "mermaid",
                        "diagram_type": "flowchart",
                        "title": title,
                        "code": code,
                        "explanation": "This diagram maps the core relationships and flow described in the sections above.",
                    }
                ),
                provider=self.name,
                model=self.model,
            )

        # 3. Student notes enhancement response
        if "enhancing existing student notes" in lower:
            return LLMResult(
                text=json.dumps(
                    {
                        "missing_concepts": ["Physical Data Independence", "Conceptual-to-Internal Mapping"],
                        "discrepancies": ["Student note stated internal level stores user views; actually the External Level defines user views while Internal Level handles physical storage."],
                        "enhancement_markdown": "## Expanded Clarification\n\nThe **External Level** customizes views for specific users, whereas the **Internal Level** manages file structures and indexes.",
                    }
                ),
                provider=self.name,
                model=self.model,
            )

        # 4. Quality evaluator response
        if "academic quality reviewer" in lower:
            return LLMResult(
                text=json.dumps(
                    {
                        "syllabus_coverage_score": 9.0,
                        "depth_score": 8.8,
                        "technical_correctness_score": 9.2,
                        "continuity_score": 8.9,
                        "example_relevance_score": 8.7,
                        "critical_errors": [],
                        "missing_topics": [],
                        "shallow_sections": [],
                        "repetition_detected": False,
                        "improvement_actions": [],
                        "summary": "Thorough, accurate, and well-structured university-level notes.",
                    }
                ),
                provider=self.name,
                model=self.model,
            )

        # 5. Educational content generation response
        if "sql joins" in lower:
            md = (
                "## 1. Why Joins Are Needed in Normalized Databases\n\n"
                "Normalized relational databases split entities into separate tables so facts are not duplicated. "
                "Because a student's name sits in `Students` while course registrations sit in `Enrollments`, "
                "**SQL Joins** dynamically recombine related rows using a shared key such as `student_id`.\n\n"
                "---\n\n"
                "## 2. Types of Joins & Syntax\n\n"
                "A join pairs rows that satisfy a **join predicate** (`ON A.id = B.student_id`).\n\n"
                "| Join Type | Keeps Unmatched Left Rows? | Keeps Unmatched Right Rows? | Common Use Case |\n"
                "| --- | --- | --- | --- |\n"
                "| **INNER JOIN** | No | No | Only students with enrollments |\n"
                "| **LEFT JOIN** | Yes (`NULL` on right) | No | All students, even without enrollments |\n"
                "| **RIGHT JOIN** | No | Yes (`NULL` on left) | All enrollments |\n"
                "| **FULL OUTER JOIN** | Yes | Yes | Complete audit across both tables |\n\n"
                "---\n\n"
                "## 3. Sample Tables, Queries & Expected Outputs\n\n"
                "Suppose `Students` has `(1, 'Asha')` and `(2, 'Rohan')`, while `Enrollments` has `(101, 1, 'DBMS')`.\n\n"
                "```sql\n"
                "SELECT s.name, e.course_code\n"
                "FROM Students s\n"
                "LEFT JOIN Enrollments e ON s.student_id = e.student_id;\n"
                "```\n\n"
                "Expected output returns `('Asha', 'DBMS')` and `('Rohan', NULL)` because `LEFT JOIN` preserves every left-table row.\n"
            )
            return LLMResult(text=md, provider=self.name, model=self.model)

        # Generic deep academic output tailored to prompt topic
        md = (
            "## 1. Core Concept & Motivation\n\n"
            "This topic exists because real-world data systems require predictable rules that separate logical structure "
            "from physical implementation. Understanding *why* this mechanism is designed this way ensures you can reason about "
            "edge cases, system invariants, and trade-offs rather than memorizing terms.\n\n"
            "---\n\n"
            "## 2. Detailed Technical Breakdown & Essential Terms\n\n"
            "Each component plays a specific role in enforcing correctness and performance:\n\n"
            "- **Core Abstraction:** Isolates logical rules so higher layers remain stable when underlying details change.\n"
            "- **Invariant & Integrity:** Guarantees that operations leave the system in a valid, consistent state.\n"
            "- **Mapping & Execution:** Translates high-level requests step by step into concrete storage or query actions.\n\n"
            "| Dimension | Mechanism | Practical Effect |\n"
            "| --- | --- | --- |\n"
            "| **Correctness** | Enforces formal constraints | Prevents silent data corruption |\n"
            "| **Modularity** | Separates responsibilities | Simplifies maintenance and scaling |\n\n"
            "---\n\n"
            "## 3. Worked Example & Practical Context\n\n"
            "For example, consider a university registration workflow where a student enrolls in a course. "
            "Step 1 validates prerequisites and schema constraints; step 2 executes the state transition atomically; "
            "step 3 commits the verified record so concurrent queries observe a consistent result.\n\n"
            "$$\\text{Reliability} \\propto \\text{Strict Invariant Enforcement}$$\n"
        )
        return LLMResult(text=md, provider=self.name, model=self.model)


@pytest.fixture(autouse=True)
def clean_db():
    if TEST_DB.exists():
        TEST_DB.unlink()
    init_db()
    yield
    if TEST_DB.exists():
        TEST_DB.unlink()


@pytest.mark.anyio
async def test_adaptive_topic_planner_categories_and_non_dbms():
    # Non-DBMS algorithmic & architectural topics using deterministic fallback planner
    algo_plan = await plan_topic_structure(
        subject="Design and Analysis of Algorithms",
        semester="Sem 4",
        course_info="B.Tech CSE",
        unit_title="Unit 3: Graph Algorithms",
        topic_title="Dijkstra's Algorithm",
        subtopics=["Greedy relaxation", "Priority queue trace", "Time complexity"],
        terminology=["Shortest Path", "Relaxation", "Priority Queue"],
        prerequisites=["Weighted Graphs"],
        rag_context="",
        llm=None,
    )
    assert algo_plan.category == "algorithmic"
    assert algo_plan.needs_visual is True
    assert any("algorithm" in s.heading.lower() or "pseudocode" in s.heading.lower() for s in algo_plan.sections)

    arch_plan = await plan_topic_structure(
        subject="Operating Systems",
        semester="Sem 4",
        course_info="B.Tech CSE",
        unit_title="Unit 1: OS Structure",
        topic_title="Microkernel vs Monolithic Kernel Architecture",
        subtopics=["Kernel space", "User space", "IPC"],
        terminology=["Kernel", "System Call", "IPC"],
        prerequisites=["Computer Organization"],
        rag_context="",
        llm=None,
    )
    assert arch_plan.category == "architectural"
    assert arch_plan.visual_type == "architecture"

    btech_sys = build_course_system_prompt(
        course_info="AKTU B.Tech CSE",
        semester="Sem 5",
        subject="Database Management System",
    )
    assert "AKTU B.Tech CSE" in btech_sys
    assert "engineering degree depth" in btech_sys.lower()


def test_visual_engine_mermaid_and_svg_validation():
    raw_mermaid = "flowchart TD\n    A[External Level (User Views)] --> B[Conceptual Schema]\n    B --> end"
    fixed = sanitize_mermaid_code(raw_mermaid)
    assert 'A["External Level (User Views)"]' in fixed
    assert "endNode" in fixed
    ok, issues = validate_mermaid_syntax(fixed)
    assert ok is True, issues

    bad_ok, bad_issues = validate_mermaid_syntax("not a valid diagram\njust text")
    assert bad_ok is False
    assert bad_issues

    svg_ok, _ = validate_svg_syntax('<svg viewBox="0 0 100 50"><rect width="50" height="20"/></svg>')
    assert svg_ok is True
    xss_ok, _ = validate_svg_syntax("<svg><script>alert(1)</script></svg>")
    assert xss_ok is False


@pytest.mark.anyio
async def test_quality_evaluator_blocks_critical_errors_and_missing_topics():
    plan = TopicPlan(
        topic_title="Normalization",
        category="procedural",
        sections=[
            PlannedSection(heading="Anomalies", purpose="Explain anomalies"),
            PlannedSection(heading="1NF to BCNF", purpose="Explain normal forms"),
        ],
    )
    # Missing BCNF and contains unclosed code block (truncated)
    bad_md = "## 1. Anomalies\n\nShort text.\n\n```sql\nSELECT * FROM t;"
    evaluation = await evaluate_notes_quality(
        subject="DBMS",
        plan=plan,
        subtopics=["1NF", "BCNF"],
        markdown_notes=bad_md,
        visual=None,
        llm=None,
    )
    assert evaluation.passed is False
    assert "BCNF" in evaluation.missing_topics
    assert any("truncated" in err.lower() or "fence" in err.lower() for err in evaluation.critical_errors)


@pytest.mark.anyio
async def test_student_notes_preservation_and_discrepancy_flagging():
    llm = MockCourseLLM()
    rag = RagTitanEngine()
    student_chunks = rag.chunk_document(
        "Three-schema architecture has internal, conceptual and external levels. Internal level defines user views.",
        source="my_class_notes.txt",
        doc_type="student_notes",
    )
    ref_chunks = rag.chunk_document(
        "In Three-schema architecture, the External Level defines user views while the Internal Level manages physical storage.",
        source="textbook_ref.pdf",
        doc_type="reference",
    )

    result = await run_topic_enhancement_pipeline(
        subject="Database Management System",
        semester="Sem 5",
        course_info="AKTU B.Tech",
        unit_title="Unit 1",
        topic_title="Three-schema architecture",
        subtopics=["External Level", "Conceptual Level", "Internal Level", "Logical vs Physical Data Independence"],
        terminology=["External Level", "Conceptual Level", "Internal Level", "Data Independence"],
        prerequisites=["DBMS Overview"],
        relationships=["Enables Logical & Physical Data Independence"],
        course_documents=[*student_chunks, *ref_chunks],
        llm=llm,
    )

    md = result["markdown"]
    assert "Original Student Notes (Preserved Verbatim)" in md
    assert "Internal level defines user views." in md
    assert "Discrepancies Flagged" in md
    assert result["evaluation"]["passed"] is True


def test_acceptance_five_dbms_topics_and_mkdocs_rendering(monkeypatch):
    llm = MockCourseLLM()
    monkeypatch.setattr(app_main, "_resolve_llm", lambda **kwargs: llm)

    syllabus_text = (
        "Subject: Database Management System\n"
        "Unit 1: DBMS Foundations & Modeling\n"
        "- Introduction to DBMS\n"
        "- Three-schema architecture\n"
        "Unit 2: Relational Querying & Design\n"
        "- Normalization\n"
        "- SQL Joins\n"
        "Unit 3: Transaction Management\n"
        "- Transactions and ACID properties\n"
    )

    with TestClient(app_main.app) as client:
        created = client.post(
            "/api/notebooks",
            json={
                "name": "DBMS Acceptance",
                "semester": "Sem 5",
                "course_info": "AKTU B.Tech",
                "subject": "Database Management System",
            },
        )
        assert created.status_code == 201
        nb_id = created.json()["id"]

        syl_res = client.post(
            f"/api/notebooks/{nb_id}/syllabus/upload",
            files={"file": ("dbms_syllabus.txt", syllabus_text.encode("utf-8"), "text/plain")},
        )
        assert syl_res.status_code == 200
        assert syl_res.json()["stats"]["topics"] == 5

        built = client.post(f"/api/notebooks/{nb_id}/build-docs")
        assert built.status_code == 200
        nb = built.json()
        assert nb["stats"]["generated_topics"] == 5

        categories_seen = set()
        for unit in nb["units"]:
            for topic in unit["topics"]:
                assert topic["evaluation"]["passed"] is True
                assert topic["evaluation"]["diagram_valid"] is True
                assert len(topic["markdown_notes"]) > 300
                categories_seen.add(topic["plan"]["category"])

        # Verify distinct adaptive topic categories were selected
        assert {"conceptual", "architectural", "procedural", "practical"}.issubset(categories_seen)

        # Verify MkDocs Material HTML renders home, Mermaid, tables, and code blocks
        site_index = client.get(nb["docs_url"])
        assert site_index.status_code == 200
        assert "mermaid" in site_index.text.lower()

        sql_link_match = re.search(r'href="([^"]*topic-2-sql-joins/?)"', site_index.text)
        assert sql_link_match is not None
        sql_joins_html = client.get(f"{nb['docs_url']}{sql_link_match.group(1).lstrip('/')}")
        assert sql_joins_html.status_code == 200
        assert "<h2" in sql_joins_html.text
        assert "LEFT JOIN" in sql_joins_html.text
        assert 'class="mermaid"' in sql_joins_html.text

        # Verify debug endpoint returns full plan & evaluation report
        first_topic_id = nb["units"][0]["topics"][0]["id"]
        debug_res = client.get(f"/api/topics/{first_topic_id}/debug")
        assert debug_res.status_code == 200
        assert "plan" in debug_res.json()
        assert "evaluation" in debug_res.json()

        # Verify clean_markdown_output strips fences
        assert not clean_markdown_output("```markdown\n## 1. A\nBody\n```").startswith("```")
