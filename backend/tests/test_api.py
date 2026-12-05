from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path(__file__).resolve().parent / "test_notebook.db"
os.environ["NOTEBOOK_DB_PATH"] = str(TEST_DB)

from backend.app import main as app_main  # noqa: E402
from backend.app.db import init_db  # noqa: E402


@pytest.fixture(autouse=True)
def clean_db():
    if TEST_DB.exists():
        TEST_DB.unlink()
    init_db()
    yield
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_ocr_and_real_mkdocs_material_site_build(monkeypatch):
    def fake_ocr(filename, content):
        return (
            "Subject: Database Management System\n"
            "Unit 1: Introduction to DBMS\n"
            "Database Fundamentals, ER Model\n"
        )

    async def fake_generate(
        subject, unit_title, topic_title, semester="", model_override=None
    ):
        return {
            "markdown": (
                f"## 1. What is {topic_title}?\n\n"
                f"{topic_title} is explained in simple {semester} language.\n\n"
                "---\n\n"
                "## 2. Essential Words & Definitions\n\n"
                "- **Entity:** A real-world object.\n"
            ),
            "model": "gemma3:4b",
        }

    monkeypatch.setattr(app_main, "extract_text_from_image_ocr", fake_ocr)
    monkeypatch.setattr(app_main, "generate_topic_notes", fake_generate)

    with TestClient(app_main.app) as client:
        assert client.get("/").status_code == 200

        # 1. Create notebook with semester
        created = client.post(
            "/api/notebooks",
            json={
                "name": "Database Management System",
                "semester": "Sem 5",
                "subject": "Database Management System",
            },
        )
        assert created.status_code == 201
        nb_id = created.json()["id"]

        # 2. Upload screenshot image -> OCR extracts Unit 1 & topics
        img_res = client.post(
            f"/api/notebooks/{nb_id}/syllabus/upload",
            files={"file": ("unit1_screenshot.png", b"\x89PNG\r\n\x1a\nfakeimg", "image/png")},
        )
        assert img_res.status_code == 200
        nb = img_res.json()
        assert nb["source_type"] == "IMAGE"
        assert nb["stats"]["topics"] == 2

        # 3. Build real MkDocs Material static site (non-streaming)
        built = client.post(f"/api/notebooks/{nb_id}/build-docs")
        assert built.status_code == 200
        built_nb = built.json()
        docs_url = built_nb["docs_url"]
        assert docs_url == f"/site/{nb_id}/"
        assert built_nb["stats"]["generated_topics"] == 2

        # 4. Verify the served MkDocs Material HTML site loads at /site/<id>/
        site_res = client.get(docs_url)
        assert site_res.status_code == 200
        assert "Database Management System" in site_res.text
        assert "md-header" in site_res.text
