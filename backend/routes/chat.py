"""RAG chat endpoint for answering questions across uploaded PDFs."""

from flask import Blueprint, current_app, jsonify, request

from rag.llm_client import LLMError
from routes import get_client_id

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")


def _auto_title(question: str) -> str:
    clean = " ".join(question.split())
    return clean[:45] + ("..." if len(clean) > 45 else "")


@chat_bp.post("")
def ask_question():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Question cannot be empty."}), 400

    session_id = data.get("session_id")
    document_ids = data.get("document_ids") or None

    db = current_app.extensions["db"]
    rag_pipeline = current_app.extensions["rag_pipeline"]
    client_id = get_client_id()

    session = db.get_session(session_id, client_id=client_id) if session_id else None
    if not session:
        session = db.create_session(title=_auto_title(question), client_id=client_id)
    else:
        existing_msgs = db.get_messages(session["id"])
        if session["title"] == "New Chat" and len(existing_msgs) == 0:
            session = (
                db.rename_session(session["id"], _auto_title(question), client_id=client_id)
                or session
            )

    history = db.get_messages(session["id"])
    user_msg = db.add_message(
        session_id=session["id"],
        role="user",
        content=question,
    )

    try:
        result = rag_pipeline.answer_question(
            question=question,
            history=history,
            document_ids=document_ids,
            client_id=client_id,
        )
    except LLMError as exc:
        return (
            jsonify(
                {
                    "error": f"LLM service error: {exc}",
                    "session": session,
                    "user_message": user_msg,
                }
            ),
            502,
        )
    except Exception as exc:
        return (
            jsonify(
                {
                    "error": f"Unexpected error while generating answer: {exc}",
                    "session": session,
                    "user_message": user_msg,
                }
            ),
            500,
        )

    assistant_msg = db.add_message(
        session_id=session["id"],
        role="assistant",
        content=result["answer"],
        citations=result.get("citations", []),
        provider=result.get("provider"),
    )

    return (
        jsonify(
            {
                "session": db.get_session(session["id"]),
                "user_message": user_msg,
                "assistant_message": assistant_msg,
            }
        ),
        200,
    )
