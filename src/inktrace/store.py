"""SQLite persistence for InkTrace documents, recipients, and trace events."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def _now() -> str:
    return datetime.now(UTC).isoformat()


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    plain_text TEXT NOT NULL,
    sha256_of_plain TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recipients (
    doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    id INTEGER NOT NULL,
    name TEXT NOT NULL,
    contact TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (doc_id, id)
);
CREATE TABLE IF NOT EXISTS issued_copies (
    doc_id INTEGER NOT NULL,
    recipient_id INTEGER NOT NULL,
    issued_at TEXT NOT NULL,
    sha256_of_copy TEXT NOT NULL,
    PRIMARY KEY (doc_id, recipient_id),
    FOREIGN KEY (doc_id, recipient_id) REFERENCES recipients(doc_id, id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS trace_log (
    id INTEGER PRIMARY KEY,
    ts TEXT NOT NULL,
    outcome TEXT NOT NULL,
    details_json TEXT NOT NULL
);
"""


class Store:
    """A small, parameterized SQLite data-access layer."""

    def __init__(self, path: str | Path = "inktrace.db") -> None:
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def create_document(self, title: str, plain_text: str) -> int:
        digest = hashlib.sha256(plain_text.encode()).hexdigest()
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO documents(title, plain_text, sha256_of_plain, created_at) "
                "VALUES (?, ?, ?, ?)",
                (title, plain_text, digest, _now()),
            )
        return int(cursor.lastrowid)

    def documents(self) -> list[tuple[int, str]]:
        return [
            (int(row[0]), str(row[1]))
            for row in self.connection.execute("SELECT id, title FROM documents ORDER BY id")
        ]

    def document_text(self, doc_id: int) -> str | None:
        row = self.connection.execute(
            "SELECT plain_text FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        return str(row[0]) if row else None

    def add_recipient(self, doc_id: int, name: str, contact: str = "") -> int:
        row = self.connection.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM recipients WHERE doc_id = ?", (doc_id,)
        ).fetchone()
        recipient_id = int(row[0])
        with self.connection:
            self.connection.execute(
                "INSERT INTO recipients(doc_id, id, name, contact) VALUES (?, ?, ?, ?)",
                (doc_id, recipient_id, name, contact),
            )
        return recipient_id

    def recipients(self, doc_id: int) -> list[tuple[int, str, str]]:
        return [
            (int(row[0]), str(row[1]), str(row[2]))
            for row in self.connection.execute(
                "SELECT id, name, contact FROM recipients WHERE doc_id = ? ORDER BY id", (doc_id,)
            )
        ]

    def lookup_recipient(self, doc_id: int, recipient_id: int) -> str | None:
        row = self.connection.execute(
            "SELECT name FROM recipients WHERE doc_id = ? AND id = ?", (doc_id, recipient_id)
        ).fetchone()
        return str(row[0]) if row else None

    def record_issue(self, doc_id: int, recipient_id: int, copy_text: str) -> None:
        digest = hashlib.sha256(copy_text.encode()).hexdigest()
        with self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO issued_copies("
                "doc_id, recipient_id, issued_at, sha256_of_copy) VALUES (?, ?, ?, ?)",
                (doc_id, recipient_id, _now(), digest),
            )

    def log_trace(self, outcome: str, details: dict[str, object]) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO trace_log(ts, outcome, details_json) VALUES (?, ?, ?)",
                (_now(), outcome, json.dumps(details, sort_keys=True)),
            )
