"""SQLite + FTS5 local index for fast search and listing."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime
from typing import Optional

from backend.config import SQLITE_DB_PATH

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS notes (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    ai_comment TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'web',
    created_at TEXT NOT NULL,
    drive_file_id TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS imported_gmail_ids (
    gmail_message_id TEXT PRIMARY KEY,
    imported_at TEXT NOT NULL
);
"""

_CREATE_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    id UNINDEXED,
    title,
    content,
    tags_json,
    content='notes',
    content_rowid='rowid'
);
"""

_CREATE_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN
    INSERT INTO notes_fts(rowid, id, title, content, tags_json)
    VALUES (new.rowid, new.id, new.title, new.content, new.tags_json);
END;
CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN
    INSERT INTO notes_fts(notes_fts, rowid, id, title, content, tags_json)
    VALUES ('delete', old.rowid, old.id, old.title, old.content, old.tags_json);
END;
CREATE TRIGGER IF NOT EXISTS notes_au AFTER UPDATE ON notes BEGIN
    INSERT INTO notes_fts(notes_fts, rowid, id, title, content, tags_json)
    VALUES ('delete', old.rowid, old.id, old.title, old.content, old.tags_json);
    INSERT INTO notes_fts(rowid, id, title, content, tags_json)
    VALUES (new.rowid, new.id, new.title, new.content, new.tags_json);
END;
"""


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(SQLITE_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as conn:
        conn.executescript(_CREATE_TABLE + _CREATE_FTS + _CREATE_TRIGGERS)


def upsert_note(note_dict: dict) -> None:
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO notes (id, title, content, tags_json, ai_comment, source, created_at, drive_file_id)
            VALUES (:id, :title, :content, :tags_json, :ai_comment, :source, :created_at, :drive_file_id)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                content=excluded.content,
                tags_json=excluded.tags_json,
                ai_comment=excluded.ai_comment,
                drive_file_id=excluded.drive_file_id
            """,
            {
                "id": note_dict["id"],
                "title": note_dict.get("title", ""),
                "content": note_dict.get("content", ""),
                "tags_json": json.dumps(note_dict.get("tags", [])),
                "ai_comment": note_dict.get("ai_comment", ""),
                "source": note_dict.get("source", "web"),
                "created_at": str(note_dict.get("created_at", datetime.utcnow().isoformat())),
                "drive_file_id": note_dict.get("drive_file_id", ""),
            },
        )


def list_notes(limit: int = 50, offset: int = 0) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, title, tags_json, ai_comment, source, created_at FROM notes ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "tags": json.loads(r["tags_json"]),
            "ai_comment": r["ai_comment"],
            "source": r["source"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def search_notes(query: str, limit: int = 20) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            """
            SELECT n.id, n.title, n.tags_json, n.ai_comment, n.source, n.created_at
            FROM notes_fts f
            JOIN notes n ON n.id = f.id
            WHERE notes_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "tags": json.loads(r["tags_json"]),
            "ai_comment": r["ai_comment"],
            "source": r["source"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_all_ids_with_drive_ids() -> list[tuple[str, str]]:
    with _conn() as conn:
        rows = conn.execute("SELECT id, drive_file_id FROM notes").fetchall()
    return [(r["id"], r["drive_file_id"]) for r in rows]


def note_exists(note_id: str) -> bool:
    with _conn() as conn:
        row = conn.execute("SELECT 1 FROM notes WHERE id=?", (note_id,)).fetchone()
    return row is not None


def gmail_message_imported(gmail_message_id: str) -> bool:
    with _conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM imported_gmail_ids WHERE gmail_message_id=?", (gmail_message_id,)
        ).fetchone()
    return row is not None


def mark_gmail_message_imported(gmail_message_id: str) -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO imported_gmail_ids (gmail_message_id, imported_at) VALUES (?, ?)",
            (gmail_message_id, datetime.utcnow().isoformat()),
        )
