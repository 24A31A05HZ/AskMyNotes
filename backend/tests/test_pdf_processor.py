"""Tests for PDF text extraction and chunking."""

from pathlib import Path
import pytest

from rag.pdf_processor import chunk_pages, extract_pages


def test_chunk_pages_preserves_metadata_and_overlap():
    pages = [
        {"page": 1, "text": "Sentence one. " * 40},
        {"page": 2, "text": "Page two content."},
    ]
    chunks = chunk_pages(
        pages=pages,
        filename="sample.pdf",
        doc_id="doc-123",
        chunk_size=120,
        chunk_overlap=30,
    )

    assert len(chunks) >= 3
    assert chunks[0]["metadata"]["document_id"] == "doc-123"
    assert chunks[0]["metadata"]["filename"] == "sample.pdf"
    assert chunks[0]["metadata"]["page"] == 1
    assert chunks[-1]["metadata"]["page"] == 2
    assert chunks[-1]["text"] == "Page two content."


def test_extract_pages_invalid_file(tmp_path: Path):
    bad_pdf = tmp_path / "bad.pdf"
    bad_pdf.write_text("not a pdf", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not read PDF file"):
        extract_pages(bad_pdf)
