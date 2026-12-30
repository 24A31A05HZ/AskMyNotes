"""Flask application entry point for AskMyNotes."""

import os

# Keep memory usage within Render's 512 MB free-tier limit
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from pathlib import Path
from typing import Optional
from flask import Flask, jsonify
from flask_cors import CORS

from config import Config
from database import Database
from rag.llm_client import LLMClient
from rag.pipeline import RAGPipeline
from rag.vector_store import VectorStore
from routes.chat import chat_bp
from routes.documents import documents_bp
from routes.sessions import sessions_bp


def create_app(
    db: Optional[Database] = None,
    vector_store: Optional[VectorStore] = None,
    rag_pipeline: Optional[RAGPipeline] = None,
    upload_dir: Optional[Path] = None,
) -> Flask:
    """Create and configure the Flask application."""
    Config.ensure_directories()

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_UPLOAD_MB * 1024 * 1024 * 3

    CORS(
        app,
        resources={r"/api/*": {"origins": Config.CORS_ORIGINS}},
        supports_credentials=False,
    )

    app_db = db or Database(Config.SQLITE_PATH)
    app_vs = vector_store or VectorStore(Config.CHROMA_DIR)
    app_rag = rag_pipeline or RAGPipeline(
        vector_store=app_vs,
        llm_client=LLMClient(),
        top_k=Config.TOP_K_RESULTS,
    )

    app.extensions["db"] = app_db
    app.extensions["vector_store"] = app_vs
    app.extensions["rag_pipeline"] = app_rag
    app.extensions["upload_dir"] = upload_dir or Config.UPLOAD_DIR

    app.register_blueprint(documents_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(chat_bp)

    @app.get("/api/health")
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "env": Config.APP_ENV,
                    "primary_provider": Config.LLM_PROVIDER,
                    "groq_configured": bool(
                        Config.GROQ_API_KEY
                        and not Config.GROQ_API_KEY.startswith("your_")
                    ),
                }
            ),
            200,
        )

    @app.errorhandler(413)
    def file_too_large(_err):
        return (
            jsonify({"error": f"Upload exceeds maximum allowed size ({Config.MAX_UPLOAD_MB} MB per file)."}),
            413,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.PORT, debug=(Config.APP_ENV == "local"))
