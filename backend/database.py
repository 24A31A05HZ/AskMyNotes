"""SQLite database helpers for documents, chat sessions, and messages."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

from config import Config


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Lightweight SQLite wrapper with foreign-key enforcement."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or Config.SQLITE_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    filename TEXT NOT NULL,
                    stored_path TEXT NOT NULL,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    file_size INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    citations TEXT NOT NULL DEFAULT '[]',
                    provider TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                """
            )
            for table in ("documents", "sessions"):
                cols = {
                    row["name"]
                    for row in conn.execute(f"PRAGMA table_info({table});").fetchall()
                }
                if "client_id" not in cols:
                    conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN client_id TEXT NOT NULL DEFAULT 'default';"
                    )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_documents_client_id ON documents(client_id);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_sessions_client_id ON sessions(client_id);"
            )

    # --- Documents ---

    def add_document(
        self,
        doc_id: str,
        filename: str,
        stored_path: str,
        page_count: int,
        chunk_count: int,
        file_size: int,
        client_id: str = "default",
    ) -> dict[str, Any]:
        now = _utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, client_id, filename, stored_path, page_count, chunk_count, file_size, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (doc_id, client_id, filename, stored_path, page_count, chunk_count, file_size, now),
            )
        return self.get_document(doc_id, client_id=client_id)  # type: ignore[return-value]

    def list_documents(self, client_id: str = "default") -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, filename, page_count, chunk_count, file_size, created_at FROM documents WHERE client_id = ? ORDER BY created_at DESC",
                (client_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_document(
        self, doc_id: str, client_id: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        with self.connect() as conn:
            if client_id is not None:
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ? AND client_id = ?",
                    (doc_id, client_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ?", (doc_id,)
                ).fetchone()
        return dict(row) if row else None

    def delete_document(
        self, doc_id: str, client_id: Optional[str] = None
    ) -> bool:
        with self.connect() as conn:
            if client_id is not None:
                cur = conn.execute(
                    "DELETE FROM documents WHERE id = ? AND client_id = ?",
                    (doc_id, client_id),
                )
            else:
                cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return cur.rowcount > 0

    # --- Sessions ---

    def create_session(
        self, title: str = "New Chat", client_id: str = "default"
    ) -> dict[str, Any]:
        session_id = str(uuid.uuid4())
        now = _utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO sessions (id, client_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (session_id, client_id, title.strip() or "New Chat", now, now),
            )
        return self.get_session(session_id, client_id=client_id)  # type: ignore[return-value]

    def list_sessions(self, client_id: str = "default") -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, title, created_at, updated_at FROM sessions WHERE client_id = ? ORDER BY updated_at DESC",
                (client_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_session(
        self, session_id: str, client_id: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        with self.connect() as conn:
            if client_id is not None:
                row = conn.execute(
                    "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ? AND client_id = ?",
                    (session_id, client_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()
        return dict(row) if row else None

    def rename_session(
        self, session_id: str, title: str, client_id: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        now = _utc_now()
        with self.connect() as conn:
            if client_id is not None:
                cur = conn.execute(
                    "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ? AND client_id = ?",
                    (title.strip() or "Untitled Chat", now, session_id, client_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                    (title.strip() or "Untitled Chat", now, session_id),
                )
            if cur.rowcount == 0:
                return None
        return self.get_session(session_id, client_id=client_id)

    def delete_session(
        self, session_id: str, client_id: Optional[str] = None
    ) -> bool:
        with self.connect() as conn:
            if client_id is not None:
                cur = conn.execute(
                    "DELETE FROM sessions WHERE id = ? AND client_id = ?",
                    (session_id, client_id),
                )
            else:
                cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0

    def clear_session_messages(
        self, session_id: str, client_id: Optional[str] = None
    ) -> bool:
        now = _utc_now()
        with self.connect() as conn:
            if client_id is not None:
                exists = conn.execute(
                    "SELECT 1 FROM sessions WHERE id = ? AND client_id = ?",
                    (session_id, client_id),
                ).fetchone()
            else:
                exists = conn.execute(
                    "SELECT 1 FROM sessions WHERE id = ?", (session_id,)
                ).fetchone()
            if not exists:
                return False
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id)
            )
        return True

    # --- Messages ---

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        citations: Optional[list[dict[str, Any]]] = None,
        provider: Optional[str] = None,
    ) -> dict[str, Any]:
        msg_id = str(uuid.uuid4())
        now = _utc_now()
        citations_json = json.dumps(citations or [])
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, role, content, citations, provider, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, role, content, citations_json, provider, now),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id)
            )
        return {
            "id": msg_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "citations": citations or [],
            "provider": provider,
            "created_at": now,
        }

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, citations, provider, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                item["citations"] = json.loads(item["citations"] or "[]")
            except json.JSONDecodeError:
                item["citations"] = []
            result.append(item)
        return result
