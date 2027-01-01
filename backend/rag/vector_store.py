"""Lightweight SQLite-backed BM25 store for storing, querying, and deleting document chunks."""

import math
import re
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Optional

from config import Config

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
        "has", "he", "in", "is", "it", "its", "of", "on", "that", "the",
        "to", "was", "were", "will", "with", "what", "when", "where",
        "which", "who", "why", "how", "can", "could", "would", "should",
        "do", "does", "did", "this", "these", "those", "there", "their",
        "about", "into", "through", "during", "before", "after", "above",
        "below", "between", "under", "again", "further", "then", "once",
    }
)


def _tokenize(text: str) -> list[str]:
    """Tokenize text into unigrams (minus common stopwords) and bigrams."""
    raw = _TOKEN_RE.findall(text.lower())
    filtered = [t for t in raw if t not in _STOPWORDS]
    tokens = filtered if filtered else raw
    if len(tokens) > 1:
        bigrams = [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
        return tokens + bigrams
    return tokens


class VectorStore:
    """Persistent SQLite BM25 chunk store compatible with 512 MB hosts."""

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        embedding_function: Any = None,
    ) -> None:
        self.persist_dir = Path(persist_dir or Config.INDEX_DIR)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.persist_dir / "chunks.db"
        self._init_schema()

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL DEFAULT 'default',
                    document_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    page INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    token_count INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(chunks);").fetchall()
            }
            if "client_id" not in cols:
                conn.execute(
                    "ALTER TABLE chunks ADD COLUMN client_id TEXT NOT NULL DEFAULT 'default';"
                )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(document_id);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_client_id ON chunks(client_id);"
            )

    def add_chunks(
        self,
        chunks: list[dict[str, Any]],
        batch_size: int = 64,
        client_id: str = "default",
    ) -> int:
        """Store chunk records in SQLite."""
        if not chunks:
            return 0

        rows = []
        for c in chunks:
            meta = c["metadata"]
            text = c["text"]
            rows.append(
                (
                    c["id"],
                    meta.get("client_id", client_id),
                    meta["document_id"],
                    meta["filename"],
                    int(meta["page"]),
                    int(meta.get("chunk_index", 0)),
                    text,
                    len(_tokenize(text)),
                )
            )

        with self._connect() as conn:
            for i in range(0, len(rows), batch_size):
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO chunks
                        (id, client_id, document_id, filename, page, chunk_index, text, token_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows[i : i + batch_size],
                )
        return len(chunks)

    def query(
        self,
        query_text: str,
        top_k: int = 5,
        document_ids: Optional[list[str]] = None,
        client_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k relevant chunks using Okapi BM25 scoring."""
        clauses: list[str] = []
        params: list[Any] = []
        if client_id is not None:
            clauses.append("client_id = ?")
            params.append(client_id)
        if document_ids:
            placeholders = ",".join("?" for _ in document_ids)
            clauses.append(f"document_id IN ({placeholders})")
            params.extend(document_ids)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, document_id, filename, page, chunk_index, text
                FROM chunks
                {where_sql}
                ORDER BY page ASC, chunk_index ASC
                """,
                tuple(params),
            ).fetchall()

        if not rows:
            return []

        query_tokens = _tokenize(query_text)
        if not query_tokens:
            return [
                {
                    "text": r["text"],
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "page": r["page"],
                    "score": 0.1,
                }
                for r in rows[:top_k]
            ]

        doc_freqs: Counter[str] = Counter()
        doc_term_freqs: list[Counter[str]] = []
        doc_lengths: list[int] = []

        for r in rows:
            tokens = _tokenize(r["text"])
            tf = Counter(tokens)
            doc_term_freqs.append(tf)
            doc_lengths.append(len(tokens))
            for term in tf:
                doc_freqs[term] += 1

        n_docs = len(rows)
        avg_dl = sum(doc_lengths) / max(1, n_docs)
        k1 = 1.5
        b = 0.75
        unique_query_terms = list(dict.fromkeys(query_tokens))

        scored: list[tuple[float, sqlite3.Row]] = []
        for idx, r in enumerate(rows):
            tf = doc_term_freqs[idx]
            dl = doc_lengths[idx]
            score = 0.0
            for term in unique_query_terms:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                df = doc_freqs[term]
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avg_dl)))
                score += idf * ((freq * (k1 + 1.0)) / denom)
            if score > 0.0:
                scored.append((score, r))

        # For broad queries (e.g. "Summarize the documents") with zero keyword overlap,
        # return leading chunks so the LLM can still summarize the uploaded notes.
        if not scored:
            return [
                {
                    "text": r["text"],
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "page": r["page"],
                    "score": 0.1,
                }
                for r in rows[:top_k]
            ]

        scored.sort(key=lambda item: item[0], reverse=True)
        max_score = scored[0][0] or 1.0
        matches: list[dict[str, Any]] = []
        for raw_score, r in scored[:top_k]:
            matches.append(
                {
                    "text": r["text"],
                    "document_id": r["document_id"],
                    "filename": r["filename"],
                    "page": r["page"],
                    "score": round(raw_score / max_score, 4),
                }
            )
        return matches

    def delete_document(
        self, document_id: str, client_id: Optional[str] = None
    ) -> None:
        """Delete all chunks belonging to a specific document."""
        with self._connect() as conn:
            if client_id is not None:
                conn.execute(
                    "DELETE FROM chunks WHERE document_id = ? AND client_id = ?",
                    (document_id, client_id),
                )
            else:
                conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
