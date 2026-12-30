"""PDF text extraction and overlapping chunking utilities using PyPDF."""

import re
from pathlib import Path
from typing import Any
from pypdf import PdfReader


def _clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph structure."""
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(pdf_path: Path) -> tuple[list[dict[str, Any]], int]:
    """Extract text page-by-page from a PDF file.

    Returns:
        A tuple of (non-empty page dicts, total page count).
    Raises:
        ValueError: If the PDF is encrypted, unreadable, or has no extractable text.
    """
    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:
        raise ValueError(f"Could not read PDF file: {exc}") from exc

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ValueError("Encrypted PDFs are not supported.") from exc

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise ValueError("The uploaded PDF has 0 pages.")

    pages: list[dict[str, Any]] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = _clean_text(raw_text)
        if cleaned:
            pages.append({"page": idx, "text": cleaned})

    if not pages:
        raise ValueError(
            "No extractable text found in PDF (it may be a scanned image-only PDF)."
        )

    return pages, total_pages


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text into overlapping chunks, preferring natural boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap >= chunk_size:
        chunk_overlap = max(0, chunk_size // 4)

    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            # Prefer breaking at a paragraph, sentence, or space boundary
            window = text[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                pos = window.rfind(sep)
                if pos > chunk_size // 2:
                    end = start + pos + len(sep)
                    break

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks


def chunk_pages(
    pages: list[dict[str, Any]],
    filename: str,
    doc_id: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[dict[str, Any]]:
    """Convert extracted pages into chunk records with citation metadata."""
    records: list[dict[str, Any]] = []
    for page_item in pages:
        page_num = int(page_item["page"])
        text = page_item["text"]
        pieces = _split_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for idx, piece in enumerate(pieces):
            records.append(
                {
                    "id": f"{doc_id}_p{page_num}_c{idx}",
                    "text": piece,
                    "metadata": {
                        "document_id": doc_id,
                        "filename": filename,
                        "page": page_num,
                        "chunk_index": idx,
                    },
                }
            )
    return records
