"""Integration tests for Flask API endpoints (sessions, documents, chat)."""

from pathlib import Path
import pytest

from app import create_app
from database import Database
from rag.pipeline import RAGPipeline


class FakeVectorStore:
    """In-memory vector store double for fast deterministic API tests."""

    def __init__(self) -> None:
        self.chunks: list[dict] = []

    def add_chunks(self, chunks: list[dict], batch_size: int = 64) -> int:
        self.chunks.extend(chunks)
        return len(chunks)

    def query(self, query_text: str, top_k: int = 5, document_ids=None) -> list[dict]:
        results = []
        for c in self.chunks:
            meta = c["metadata"]
            if document_ids and meta["document_id"] not in document_ids:
                continue
            results.append(
                {
                    "text": c["text"],
                    "document_id": meta["document_id"],
                    "filename": meta["filename"],
                    "page": meta["page"],
                    "score": 0.95,
                }
            )
        return results[:top_k]

    def delete_document(self, document_id: str) -> None:
        self.chunks = [
            c for c in self.chunks if c["metadata"]["document_id"] != document_id
        ]


class FakeLLMClient:
    def generate(self, messages, temperature=0.2):
        return "AskMyNotes uses SQLite BM25 for document retrieval [guide.pdf, p. 1].", "groq"


@pytest.fixture()
def client(tmp_path: Path):
    db = Database(tmp_path / "test.db")
    vs = FakeVectorStore()
    rag = RAGPipeline(vector_store=vs, llm_client=FakeLLMClient(), top_k=3)
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(db=db, vector_store=vs, rag_pipeline=rag, upload_dir=upload_dir)
    app.config["TESTING"] = True
    return app.test_client(), vs, db


def test_health_endpoint(client):
    test_client, _, _ = client
    resp = test_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"


def test_session_lifecycle(client):
    test_client, _, _ = client

    # Create
    create_resp = test_client.post("/api/sessions", json={"title": "Research Notes"})
    assert create_resp.status_code == 201
    session_id = create_resp.get_json()["session"]["id"]

    # Rename
    rename_resp = test_client.patch(
        f"/api/sessions/{session_id}", json={"title": "Updated Notes"}
    )
    assert rename_resp.status_code == 200
    assert rename_resp.get_json()["session"]["title"] == "Updated Notes"

    # List
    list_resp = test_client.get("/api/sessions")
    assert len(list_resp.get_json()["sessions"]) == 1

    # Clear messages
    clear_resp = test_client.delete(f"/api/sessions/{session_id}/messages")
    assert clear_resp.status_code == 200

    # Delete
    del_resp = test_client.delete(f"/api/sessions/{session_id}")
    assert del_resp.status_code == 200


def test_chat_without_documents_returns_honest_message(client):
    test_client, _, _ = client
    resp = test_client.post("/api/chat", json={"question": "What is in the PDF?"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "No documents are currently indexed" in data["assistant_message"]["content"]
    assert data["assistant_message"]["citations"] == []


def test_chat_with_indexed_chunks_returns_citations(client):
    test_client, vs, db = client
    vs.add_chunks(
        [
            {
                "id": "doc1_p1_c0",
                "text": "AskMyNotes uses SQLite BM25 for document retrieval.",
                "metadata": {
                    "document_id": "doc1",
                    "filename": "guide.pdf",
                    "page": 1,
                    "chunk_index": 0,
                },
            }
        ]
    )
    db.add_document("doc1", "guide.pdf", "/tmp/guide.pdf", 1, 1, 1024)

    resp = test_client.post("/api/chat", json={"question": "What vector DB is used?"})
    assert resp.status_code == 200
    data = resp.get_json()
    msg = data["assistant_message"]
    assert "SQLite BM25" in msg["content"]
    assert msg["provider"] == "groq"
    assert len(msg["citations"]) == 1
    assert msg["citations"][0]["filename"] == "guide.pdf"
    assert msg["citations"][0]["page"] == 1
