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


def test_syllabus_pdf_image_and_streaming_mkdocs_flow(monkeypatch):
    async def fake_vision(image_bytes, default_subject="My Subject", model_override=None):
        return {
            "raw_text": '{"subject": "Database Management System", "units": [{"title": "Unit 1: Introduction to DBMS", "topics": ["Database Fundamentals", "ER Model"]}]}',
            "model": "gemma3:4b",
            "used_vision": True,
        }

    async def fake_stream(subject, unit_title, topic_title, mode="easy", model_override=None):
        yield {"type": "token", "text": "## Overview\n\nEasy note on ", "model": "gemma3:4b"}
        yield {"type": "token", "text": f"**{topic_title}**.", "model": "gemma3:4b"}

    monkeypatch.setattr(app_main, "extract_syllabus_from_image", fake_vision)
    monkeypatch.setattr(app_main, "stream_topic_notes", fake_stream)

    with TestClient(app_main.app) as client:
        # 1. Create notebook
        created = client.post(
            "/api/notebooks",
            json={"name": "AKTU DBMS", "subject": "Database Management System"},
        )
        assert created.status_code == 201
        nb_id = created.json()["id"]

        # 2. Upload a Unit 1 screenshot image
        img_res = client.post(
            f"/api/notebooks/{nb_id}/syllabus/upload",
            files={"file": ("unit1_screenshot.png", b"\x89PNG\r\n\x1a\nfakeimg", "image/png")},
        )
        assert img_res.status_code == 200
        nb = img_res.json()
        assert nb["source_type"] == "IMAGE"
        assert nb["stats"]["units"] == 1
        assert nb["stats"]["topics"] == 2
        topic_id = nb["units"][0]["topics"][0]["id"]

        # 3. Stream easy notes from Ollama endpoint
        stream_res = client.post(f"/api/topics/{topic_id}/stream?mode=easy")
        assert stream_res.status_code == 200
        assert "Easy note on **Database Fundamentals**." in stream_res.text

        # 4. Verify streamed notes persisted to SQLite & appear in MkDocs export
        mkdocs = client.get(f"/api/notebooks/{nb_id}/export/mkdocs")
        assert mkdocs.status_code == 200
        data = mkdocs.json()
        assert "theme:\n  name: material" in data["mkdocs_yml"]
        assert any("Easy note on **Database Fundamentals**." in md for md in data["files"].values())
