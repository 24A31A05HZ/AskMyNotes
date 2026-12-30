"""Tests for SQLite-backed BM25 VectorStore."""

from pathlib import Path
from rag.vector_store import VectorStore


def test_add_query_filter_and_delete(tmp_path: Path):
    vs = VectorStore(persist_dir=tmp_path)
    chunks = [
        {
            "id": "doc1_p1_c0",
            "text": "Cloud computing provides on-demand network access to shared resources.",
            "metadata": {
                "document_id": "doc1",
                "filename": "cloud.pdf",
                "page": 1,
                "chunk_index": 0,
            },
        },
        {
            "id": "doc1_p2_c0",
            "text": "Virtualization allows multiple operating systems to run on one host.",
            "metadata": {
                "document_id": "doc1",
                "filename": "cloud.pdf",
                "page": 2,
                "chunk_index": 0,
            },
        },
        {
            "id": "doc2_p1_c0",
            "text": "SQLite stores relational tables in a single local database file.",
            "metadata": {
                "document_id": "doc2",
                "filename": "db.pdf",
                "page": 1,
                "chunk_index": 0,
            },
        },
    ]

    assert vs.add_chunks(chunks) == 3

    # Exact topic match ranks the right chunk first
    results = vs.query("What is virtualization?", top_k=2)
    assert len(results) == 1
    assert results[0]["filename"] == "cloud.pdf"
    assert results[0]["page"] == 2
    assert results[0]["score"] == 1.0

    # Document ID filtering
    filtered = vs.query("database", top_k=2, document_ids=["doc1"])
    assert filtered == [] or all(r["document_id"] == "doc1" for r in filtered)

    # Broad query with no keyword overlap still returns leading chunks for summarization
    broad = vs.query("Summarize everything", top_k=2)
    assert len(broad) == 2

    # Delete removes only target document
    vs.delete_document("doc1")
    remaining = vs.query("SQLite database", top_k=5)
    assert len(remaining) == 1
    assert remaining[0]["document_id"] == "doc2"
