"""Document upload, listing, viewing, and deletion routes."""

import uuid
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request, send_file
from werkzeug.utils import secure_filename

from config import Config
from rag.pdf_processor import chunk_pages, extract_pages
from routes import get_client_id

documents_bp = Blueprint("documents", __name__, url_prefix="/api/documents")


@documents_bp.get("")
def list_documents():
    db = current_app.extensions["db"]
    client_id = get_client_id()
    return jsonify({"documents": db.list_documents(client_id=client_id)}), 200


@documents_bp.post("/upload")
def upload_documents():
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        return jsonify({"error": "No PDF files provided."}), 400

    client_id = get_client_id()

    db = current_app.extensions["db"]
    vector_store = current_app.extensions["vector_store"]
    upload_dir: Path = current_app.extensions["upload_dir"]
    max_bytes = Config.MAX_UPLOAD_MB * 1024 * 1024

    uploaded = []
    errors = []

    for file in files:
        original_name = (file.filename or "").strip()
        if not original_name:
            continue

        safe_name = secure_filename(original_name) or "document.pdf"
        if not safe_name.lower().endswith(".pdf"):
            errors.append({"filename": original_name, "error": "Only PDF files are supported."})
            continue

        doc_id = str(uuid.uuid4())
        stored_path = upload_dir / f"{doc_id}_{safe_name}"
        file.save(str(stored_path))

        file_size = stored_path.stat().st_size
        if file_size == 0:
            stored_path.unlink(missing_ok=True)
            errors.append({"filename": original_name, "error": "File is empty."})
            continue

        if file_size > max_bytes:
            stored_path.unlink(missing_ok=True)
            errors.append(
                {
                    "filename": original_name,
                    "error": f"File exceeds {Config.MAX_UPLOAD_MB} MB limit.",
                }
            )
            continue

        try:
            pages, total_pages = extract_pages(stored_path)
            chunks = chunk_pages(
                pages=pages,
                filename=original_name,
                doc_id=doc_id,
                chunk_size=Config.CHUNK_SIZE,
                chunk_overlap=Config.CHUNK_OVERLAP,
            )
            chunk_count = vector_store.add_chunks(chunks, client_id=client_id)
            record = db.add_document(
                doc_id=doc_id,
                filename=original_name,
                stored_path=str(stored_path),
                page_count=total_pages,
                chunk_count=chunk_count,
                file_size=file_size,
                client_id=client_id,
            )
            uploaded.append(record)
        except Exception as exc:
            stored_path.unlink(missing_ok=True)
            errors.append({"filename": original_name, "error": str(exc)})

    if not uploaded and errors:
        return jsonify({"error": errors[0]["error"], "errors": errors}), 400

    status_code = 201 if uploaded else 400
    return jsonify({"documents": uploaded, "errors": errors}), status_code


@documents_bp.get("/<doc_id>/file")
def view_document(doc_id: str):
    db = current_app.extensions["db"]
    client_id = get_client_id()
    doc = db.get_document(doc_id, client_id=client_id)
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    file_path = Path(doc["stored_path"])
    if not file_path.exists():
        return jsonify({"error": "PDF file is no longer available on disk."}), 404

    return send_file(
        str(file_path),
        mimetype="application/pdf",
        as_attachment=False,
        download_name=doc["filename"],
    )


@documents_bp.delete("/<doc_id>")
def delete_document(doc_id: str):
    db = current_app.extensions["db"]
    vector_store = current_app.extensions["vector_store"]
    client_id = get_client_id()

    doc = db.get_document(doc_id, client_id=client_id)
    if not doc:
        return jsonify({"error": "Document not found."}), 404

    vector_store.delete_document(doc_id, client_id=client_id)
    db.delete_document(doc_id, client_id=client_id)

    file_path = Path(doc["stored_path"])
    file_path.unlink(missing_ok=True)

    return jsonify({"deleted": True, "id": doc_id}), 200
