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


def test_client_id_isolation_in_vector_store(tmp_path: Path):
    vs = VectorStore(persist_dir=tmp_path)
    vs.add_chunks(
        [
            {
                "id": "a_1",
                "text": "Alpha secret project notes.",
                "metadata": {
                    "document_id": "docA",
                    "filename": "alpha.pdf",
                    "page": 1,
                    "chunk_index": 0,
                },
            }
        ],
        client_id="client-a",
    )
    vs.add_chunks(
        [
            {
                "id": "b_1",
                "text": "Beta public project notes.",
                "metadata": {
                    "document_id": "docB",
                    "filename": "beta.pdf",
                    "page": 1,
                    "chunk_index": 0,
                },
            }
        ],
        client_id="client-b",
    )

    res_a = vs.query("project notes", top_k=5, client_id="client-a")
    assert len(res_a) == 1
    assert res_a[0]["filename"] == "alpha.pdf"

    res_b = vs.query("project notes", top_k=5, client_id="client-b")
    assert len(res_b) == 1
    assert res_b[0]["filename"] == "beta.pdf"

    # Deleting docA as client-b does not delete client-a's chunks
    vs.delete_document("docA", client_id="client-b")
    assert len(vs.query("Alpha", top_k=5, client_id="client-a")) == 1
