"""ChromaDB vector store wrapper for storing, querying, and deleting document chunks."""

import gc
from pathlib import Path
from typing import Any, Optional
import chromadb
from chromadb.config import Settings

from config import Config
from rag.embeddings import get_embedding_function


class VectorStore:
    """Persistent ChromaDB collection for document chunk embeddings."""

    COLLECTION_NAME = "documind_chunks"

    def __init__(
        self,
        persist_dir: Optional[Path] = None,
        embedding_function: Any = None,
    ) -> None:
        self.persist_dir = Path(persist_dir or Config.CHROMA_DIR)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.embedding_function = embedding_function or get_embedding_function()
        self.client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[dict[str, Any]], batch_size: int = 16) -> int:
        """Embed and store chunk records in ChromaDB."""
        if not chunks:
            return 0

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            self.collection.upsert(
                ids=[c["id"] for c in batch],
                documents=[c["text"] for c in batch],
                metadatas=[c["metadata"] for c in batch],
            )
        gc.collect()
        return len(chunks)

    def query(
        self,
        query_text: str,
        top_k: int = 5,
        document_ids: Optional[list[str]] = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k relevant chunks with similarity scores and metadata."""
        count = self.collection.count()
        if count == 0:
            return []

        n_results = min(top_k, count)
        where_filter = (
            {"document_id": {"$in": document_ids}} if document_ids else None
        )

        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        matches: list[dict[str, Any]] = []
        for text, meta, dist in zip(docs, metas, dists):
            matches.append(
                {
                    "text": text,
                    "document_id": meta.get("document_id", ""),
                    "filename": meta.get("filename", "Unknown.pdf"),
                    "page": meta.get("page", 1),
                    "score": round(max(0.0, 1.0 - float(dist)), 4),
                }
            )
        return matches

    def delete_document(self, document_id: str) -> None:
        """Delete all vector chunks belonging to a specific document."""
        self.collection.delete(where={"document_id": document_id})
