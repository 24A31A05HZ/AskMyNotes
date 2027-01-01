"""Chat session CRUD and message history routes."""

from flask import Blueprint, current_app, jsonify, request
from routes import get_client_id

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api/sessions")


@sessions_bp.get("")
def list_sessions():
    db = current_app.extensions["db"]
    client_id = get_client_id()
    return jsonify({"sessions": db.list_sessions(client_id=client_id)}), 200


@sessions_bp.post("")
def create_session():
    db = current_app.extensions["db"]
    client_id = get_client_id()
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "New Chat").strip()
    session = db.create_session(title=title, client_id=client_id)
    return jsonify({"session": session}), 201


@sessions_bp.get("/<session_id>")
def get_session(session_id: str):
    db = current_app.extensions["db"]
    client_id = get_client_id()
    session = db.get_session(session_id, client_id=client_id)
    if not session:
        return jsonify({"error": "Session not found."}), 404
    messages = db.get_messages(session_id)
    return jsonify({"session": session, "messages": messages}), 200


@sessions_bp.patch("/<session_id>")
def rename_session(session_id: str):
    db = current_app.extensions["db"]
    client_id = get_client_id()
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Title cannot be empty."}), 400
    session = db.rename_session(session_id, title, client_id=client_id)
    if not session:
        return jsonify({"error": "Session not found."}), 404
    return jsonify({"session": session}), 200


@sessions_bp.delete("/<session_id>")
def delete_session(session_id: str):
    db = current_app.extensions["db"]
    client_id = get_client_id()
    deleted = db.delete_session(session_id, client_id=client_id)
    if not deleted:
        return jsonify({"error": "Session not found."}), 404
    return jsonify({"deleted": True, "id": session_id}), 200


@sessions_bp.delete("/<session_id>/messages")
def clear_messages(session_id: str):
    db = current_app.extensions["db"]
    client_id = get_client_id()
    cleared = db.clear_session_messages(session_id, client_id=client_id)
    if not cleared:
        return jsonify({"error": "Session not found."}), 404
    return jsonify({"cleared": True, "session_id": session_id}), 200
