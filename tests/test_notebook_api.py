from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated SQLite DB and offline LLM target for fast deterministic tests
TEST_DB_PATH = Path(__file__).resolve().parent / "test_notebook.db"
os.environ["NOTEBOOK_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["NOTEBOOK_STORAGE_DIR"] = str(Path(__file__).resolve().parent / "test_storage")
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:1"

from ai_engine.llm.base import LLMResponse  # noqa: E402
from ai_engine.llm.ollama import OllamaProvider  # noqa: E402
from ai_engine.rag.rag_titan_adapter import RagTitanAdapter  # noqa: E402
from ai_engine.syllabus.parser import parse_syllabus_structure  # noqa: E402
from backend.app.core.database import Base, engine  # noqa: E402
from backend.app.main import app  # noqa: E402
from notes_engine.validation.markdown_validator import validate_markdown  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db(monkeypatch):
    async def fake_generate(self, prompt, system_prompt="", temperature=0.3, max_tokens=2048):
        return LLMResponse(
            text="",
            provider=self.name,
            model=self.model,
            used_fallback=True,
            error="offline test mode",
        )

    monkeypatch.setattr(OllamaProvider, "generate", fake_generate)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_rag_titan_and_syllabus_parser_units():
    adapter = RagTitanAdapter(chunk_size=60, overlap=10)
    chunks = adapter.chunk_document(
        "Unit 1: Introduction to DBMS\n\nER Model defines entities and relationships.\n\nNormalization removes redundancy.",
        source="aktu_dbms.txt",
    )
    assert len(chunks) >= 2
    retrieved = adapter.retrieve("ER Model entities", chunks, top_k=2)
    assert retrieved
    assert "ER Model" in retrieved[0].text

    parsed = parse_syllabus_structure(
        "Subject: Database Management System\nUnit 1: Introduction to DBMS\nDatabase Fundamentals, Database Architecture, ER Model",
        default_subject="DBMS",
    )
    assert parsed["subjects"][0]["title"] == "Database Management System"
    assert len(parsed["subjects"][0]["units"][0]["topics"]) == 3

    report = validate_markdown("# Title\n\n```mermaid\nflowchart TD\nA --> B\n```\n")
    assert report.valid is True
    assert report.mermaid_blocks == 1


def test_end_to_end_notebook_syllabus_notes_pyqs_and_settings():
    with TestClient(app) as client:
        # 1. Health check
        assert client.get("/api/health").status_code == 200

        # 2. Create notebook
        created = client.post(
            "/api/notebooks",
            json={
                "name": "AKTU Semester Preparation",
                "track": "AKTU / B.Tech Semester Exam",
                "initial_subject": "Database Management System",
            },
        )
        assert created.status_code == 201
        nb = created.json()
        nb_id = nb["id"]
        assert nb["name"] == "AKTU Semester Preparation"

        # 3. Load AKTU DBMS sample syllabus and verify hierarchy
        syl_res = client.post(f"/api/notebooks/{nb_id}/syllabus/sample")
        assert syl_res.status_code == 200
        syl_nb = syl_res.json()
        assert syl_nb["stats"]["subjects"] == 1
        assert syl_nb["stats"]["units"] == 3
        assert syl_nb["stats"]["topics"] >= 10
        first_unit = syl_nb["subjects"][0]["units"][0]
        first_topic = first_unit["topics"][0]

        # 4. Edit syllabus hierarchy (add topic)
        added = client.post(
            f"/api/notebooks/{nb_id}/units/{first_unit['id']}/topics",
            json={"title": "Codd Rules"},
        )
        assert added.status_code == 200
        assert added.json()["stats"]["topics"] == syl_nb["stats"]["topics"] + 1

        # 5. Generate 12-section topic notes (grounded with RAG-Titan)
        gen_res = client.post(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/notes/generate"
        )
        assert gen_res.status_code == 200
        gen_data = gen_res.json()
        sections = gen_data["topic"]["sections"]
        assert len(sections) == 12
        assert gen_data["validation"]["valid"] is True
        assert gen_data["validation"]["mermaid_blocks"] >= 1

        # 6. Edit section #1 and verify user edits are preserved across regeneration
        edited_sections = []
        for sec in sections:
            if sec["key"] == "introduction":
                edited_sections.append(
                    {
                        **sec,
                        "content": "My custom student intro note for Database Fundamentals.",
                        "user_edited": True,
                    }
                )
            else:
                edited_sections.append(sec)

        save_res = client.put(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/notes",
            json={"sections": edited_sections},
        )
        assert save_res.status_code == 200
        assert save_res.json()["topic"]["note_status"] == "edited"

        regen_all = client.post(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/notes/generate"
        )
        assert regen_all.status_code == 200
        intro_after = next(
            s
            for s in regen_all.json()["topic"]["sections"]
            if s["key"] == "introduction"
        )
        assert "My custom student intro note" in intro_after["content"]

        # 7. Regenerate single section ("simpler")
        sec_regen = client.post(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/notes/sections/detailed_explanation/regenerate",
            json={"action": "simpler"},
        )
        assert sec_regen.status_code == 200
        assert len(sec_regen.json()["topic"]["sections"]) == 12

        # 8. Practice & Revision generation
        prac_res = client.post(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/practice/generate"
        )
        assert prac_res.status_code == 200
        assert prac_res.json()["practice"]["source_type"] == "ai_practice"

        rev_res = client.post(
            f"/api/notebooks/{nb_id}/topics/{first_topic['id']}/revision/generate"
        )
        assert rev_res.status_code == 200
        assert "quick_summary" in rev_res.json()["revision"]
        assert "important_differences" in rev_res.json()["revision"]

        # 9. PYQ upload & solution generation
        pyq_upload = client.post(
            f"/api/notebooks/{nb_id}/pyqs/upload",
            files={
                "file": (
                    "aktu_dbms_pyq.txt",
                    b"Q1. Explain Database Architecture and three-schema level (AKTU 2023, 10 marks).\nQ2. Define ER Model with entity and relationship example (2022, 7 marks).",
                    "text/plain",
                )
            },
        )
        assert pyq_upload.status_code == 200
        pyqs = pyq_upload.json()["pyqs"]
        assert len(pyqs) == 2
        assert pyqs[0]["source_type"] == "uploaded_pyq"

        solve_res = client.post(f"/api/pyqs/{pyqs[0]['id']}/solve")
        assert solve_res.status_code == 200
        assert len(solve_res.json()["solution"]) > 20

        # 10. Cross-notebook search, MkDocs export, & LLM provider switch
        search_res = client.get("/api/search", params={"q": "Database"})
        assert search_res.status_code == 200
        assert len(search_res.json()["results"]) >= 1

        mkdocs_res = client.get(f"/api/notebooks/{nb_id}/export/mkdocs")
        assert mkdocs_res.status_code == 200
        assert "theme:\n  name: material" in mkdocs_res.json()["mkdocs_yml"]
        assert len(mkdocs_res.json()["files"]) >= 10

        settings_res = client.put(
            "/api/settings/llm",
            json={
                "provider": "groq",
                "ollama_base_url": "http://localhost:11434",
                "ollama_model": "llama3.1:8b",
                "groq_model": "llama-3.3-70b-versatile",
                "groq_api_key": "",
            },
        )
        assert settings_res.status_code == 200
        assert settings_res.json()["provider"] == "groq"
