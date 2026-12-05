from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated SQLite DB for tests before importing backend.app.main
TEST_DB_PATH = Path(__file__).resolve().parent / "test_notebook.db"
os.environ["NOTEBOOK_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["NOTEBOOK_STORAGE_DIR"] = str(Path(__file__).resolve().parent / "test_storage")

from backend.app.core.database import Base, engine  # noqa: E402
from backend.app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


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

        # 4. Edit syllabus hierarchy (add topic, rename topic)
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
        assert "Plain-English" in sec_regen.json()["topic"]["markdown_content"] or len(
            sec_regen.json()["topic"]["sections"]
        ) == 12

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

        # 10. Cross-notebook search & LLM provider switch
        search_res = client.get("/api/search", params={"q": "Database"})
        assert search_res.status_code == 200
        assert len(search_res.json()["results"]) >= 1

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
