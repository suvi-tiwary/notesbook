from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path(__file__).resolve().parent / "test_notebook.db"
os.environ["NOTEBOOK_DB_PATH"] = str(TEST_DB)

from backend.app import main as app_main  # noqa: E402
from backend.app.db import init_db  # noqa: E402
from backend.app.ollama_service import clean_markdown_output  # noqa: E402


@pytest.fixture(autouse=True)
def clean_db():
    if TEST_DB.exists():
        TEST_DB.unlink()
    init_db()
    yield
    if TEST_DB.exists():
        TEST_DB.unlink()


def test_clean_markdown_strips_outer_fence_and_fixes_lists():
    raw = "```markdown\n## 1. Overview\nKey points:\n* **Entity:** Real object\n* **Key:** Unique ID\n```"
    cleaned = clean_markdown_output(raw)
    assert not cleaned.startswith("```")
    assert "## 1. Overview" in cleaned
    assert "\n\n* **Entity:**" in cleaned


def test_ocr_subtopics_grouping_and_mkdocs_rendering(monkeypatch):
    def fake_ocr(filename, content):
        return (
            "Subject: Database Management System\n"
            "Unit 1: Introduction to DBMS\n"
            "Introduction: Overview, Database System vs File System, Architecture\n"
            "ER Model: Entity, Attributes, Keys\n"
        )

    async def fake_generate(
        subject, unit_title, topic_title, subtopics=None, semester="", model_override=None
    ):
        subs = subtopics or [topic_title]
        body = "\n\n".join(
            f"## {i}. {s}\n\n**{s}** is explained simply here.\n\n- **Point:** Clear concept."
            for i, s in enumerate(subs, start=1)
        )
        # Simulate LLM returning fenced markdown to verify cleaner strips it
        return {"markdown": clean_markdown_output(f"```markdown\n{body}\n```"), "model": "gemma3:4b"}

    monkeypatch.setattr(app_main, "extract_text_from_image_ocr", fake_ocr)
    monkeypatch.setattr(app_main, "generate_topic_notes", fake_generate)

    with TestClient(app_main.app) as client:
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

        img_res = client.post(
            f"/api/notebooks/{nb_id}/syllabus/upload",
            files={"file": ("unit1_screenshot.png", b"\x89PNG\r\n\x1a\nfakeimg", "image/png")},
        )
        assert img_res.status_code == 200
        nb = img_res.json()
        # 2 grouped topics instead of 6 micro-topics
        assert nb["stats"]["topics"] == 2
        assert nb["units"][0]["topics"][0]["subtopics"] == [
            "Overview",
            "Database System vs File System",
            "Architecture",
        ]

        built = client.post(f"/api/notebooks/{nb_id}/build-docs")
        assert built.status_code == 200
        docs_url = built.json()["docs_url"]
        assert docs_url == f"/site/{nb_id}/"

        # Verify generated topic HTML has real headings & bold, NOT wrapped in code blocks
        topic_html = client.get(f"{docs_url}unit-1-unit-1-introduction-to-dbms/topic-1-introduction/")
        assert topic_html.status_code == 200
        assert "<h2" in topic_html.text
        assert "<strong>Overview</strong>" in topic_html.text
        assert "Database System vs File System" in topic_html.text
