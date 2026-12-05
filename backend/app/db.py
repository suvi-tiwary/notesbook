from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BACKEND_DIR / "storage" / "notebook.db"
SITES_DIR = BACKEND_DIR / "storage" / "sites"


def get_db_path() -> Path:
    raw = os.getenv("NOTEBOOK_DB_PATH", "").strip()
    path = Path(raw) if raw else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_conn():
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    SITES_DIR.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notebooks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                semester TEXT NOT NULL DEFAULT 'Sem 5',
                subject TEXT NOT NULL DEFAULT '',
                source_filename TEXT NOT NULL DEFAULT '',
                source_type TEXT NOT NULL DEFAULT '',
                docs_url TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS units (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                unit_id INTEGER NOT NULL REFERENCES units(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                subtopics TEXT NOT NULL DEFAULT '[]',
                sort_order INTEGER NOT NULL DEFAULT 0,
                markdown_notes TEXT NOT NULL DEFAULT '',
                model_used TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        nb_cols = {r["name"] for r in conn.execute("PRAGMA table_info(notebooks)").fetchall()}
        if "semester" not in nb_cols:
            conn.execute("ALTER TABLE notebooks ADD COLUMN semester TEXT NOT NULL DEFAULT 'Sem 5'")
        if "docs_url" not in nb_cols:
            conn.execute("ALTER TABLE notebooks ADD COLUMN docs_url TEXT NOT NULL DEFAULT ''")

        t_cols = {r["name"] for r in conn.execute("PRAGMA table_info(topics)").fetchall()}
        if "subtopics" not in t_cols:
            conn.execute("ALTER TABLE topics ADD COLUMN subtopics TEXT NOT NULL DEFAULT '[]'")


def _parse_subtopics(raw: str) -> list[str]:
    try:
        val = json.loads(raw or "[]")
        return [str(x) for x in val if str(x).strip()] if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def serialize_notebook(conn: sqlite3.Connection, notebook_id: int) -> dict[str, Any] | None:
    nb = conn.execute("SELECT * FROM notebooks WHERE id = ?", (notebook_id,)).fetchone()
    if nb is None:
        return None

    unit_rows = conn.execute(
        "SELECT * FROM units WHERE notebook_id = ? ORDER BY sort_order, id",
        (notebook_id,),
    ).fetchall()

    units: list[dict[str, Any]] = []
    total_topics = 0
    generated_topics = 0

    for u in unit_rows:
        topic_rows = conn.execute(
            "SELECT * FROM topics WHERE unit_id = ? ORDER BY sort_order, id",
            (u["id"],),
        ).fetchall()
        topics = []
        for t in topic_rows:
            total_topics += 1
            if t["markdown_notes"].strip():
                generated_topics += 1
            topics.append(
                {
                    "id": t["id"],
                    "unit_id": t["unit_id"],
                    "title": t["title"],
                    "subtopics": _parse_subtopics(t["subtopics"]),
                    "sort_order": t["sort_order"],
                    "markdown_notes": t["markdown_notes"],
                    "model_used": t["model_used"],
                    "updated_at": t["updated_at"],
                }
            )
        units.append(
            {
                "id": u["id"],
                "notebook_id": u["notebook_id"],
                "title": u["title"],
                "sort_order": u["sort_order"],
                "topics": topics,
            }
        )

    return {
        "id": nb["id"],
        "name": nb["name"],
        "semester": nb["semester"],
        "subject": nb["subject"],
        "source_filename": nb["source_filename"],
        "source_type": nb["source_type"],
        "docs_url": nb["docs_url"],
        "created_at": nb["created_at"],
        "stats": {
            "units": len(units),
            "topics": total_topics,
            "generated_topics": generated_topics,
        },
        "units": units,
    }


def list_notebooks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT id FROM notebooks ORDER BY id DESC").fetchall()
    return [
        nb
        for r in rows
        if (nb := serialize_notebook(conn, r["id"])) is not None
    ]


def replace_notebook_structure(
    conn: sqlite3.Connection,
    notebook_id: int,
    *,
    subject: str,
    source_filename: str,
    source_type: str,
    units_data: list[dict[str, Any]],
) -> dict[str, Any] | None:
    conn.execute(
        "UPDATE notebooks SET subject = ?, source_filename = ?, source_type = ?, docs_url = '' WHERE id = ?",
        (subject, source_filename, source_type, notebook_id),
    )
    conn.execute("DELETE FROM units WHERE notebook_id = ?", (notebook_id,))

    for u_idx, unit in enumerate(units_data):
        cur = conn.execute(
            "INSERT INTO units (notebook_id, title, sort_order) VALUES (?, ?, ?)",
            (notebook_id, unit["title"], u_idx),
        )
        unit_id = cur.lastrowid
        for t_idx, topic_item in enumerate(unit.get("topics", [])):
            if isinstance(topic_item, dict):
                t_title = str(topic_item.get("title") or "").strip()
                t_subs = [str(s).strip() for s in (topic_item.get("subtopics") or []) if str(s).strip()]
            else:
                t_title = str(topic_item).strip()
                t_subs = []
            if not t_title:
                continue
            conn.execute(
                "INSERT INTO topics (unit_id, title, subtopics, sort_order) VALUES (?, ?, ?, ?)",
                (unit_id, t_title, json.dumps(t_subs), t_idx),
            )

    return serialize_notebook(conn, notebook_id)
