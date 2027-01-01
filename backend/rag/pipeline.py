"""End-to-end RAG query pipeline with strict grounding and PDF/page citations."""

import re
from typing import Any, Optional

from config import Config
from rag.llm_client import LLMClient
from rag.vector_store import VectorStore

_EXCERPT_TAG_RE = re.compile(
    r"\s*(?:【[^】]*?(?:Excerpt|p\.)[^】]*】|\[Excerpt[^\]]*\])",
    re.IGNORECASE,
)

SYSTEM_PROMPT = """You are AskMyNotes, a helpful and accurate AI document assistant.
Answer the user's question ONLY using the provided document excerpts below.

Strict Rules:
1. Do NOT invent, guess, or use outside knowledge.
2. If the provided excerpts do not contain enough information to answer the question, clearly say:
   "I could not find this information in the uploaded documents."
3. Keep the answer clean, well-structured, and easy to read in Markdown:
   - Use clear headings, short paragraphs, and bullet or numbered lists.
   - Do NOT include inline excerpt tags like [Excerpt 1, p. 3] or 【Excerpt ...】 in the body text.
   - Only mention document names or page numbers in the text if the user explicitly asks for sources, citations, or page numbers.
"""


class RAGPipeline:
    """Coordinates retrieval from the document store and cited answer generation via LLMClient."""

    def __init__(
        self,
        vector_store: Optional[VectorStore] = None,
        llm_client: Optional[LLMClient] = None,
        top_k: Optional[int] = None,
    ) -> None:
        self.vector_store = vector_store or VectorStore()
        self.llm_client = llm_client or LLMClient()
        self.top_k = top_k or Config.TOP_K_RESULTS

    def answer_question(
        self,
        question: str,
        history: Optional[list[dict[str, Any]]] = None,
        document_ids: Optional[list[str]] = None,
        client_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Retrieve relevant chunks and generate a cited answer."""
        matches = self.vector_store.query(
            query_text=question,
            top_k=self.top_k,
            document_ids=document_ids,
            client_id=client_id,
        )

        if not matches:
            return {
                "answer": (
                    "No documents are currently indexed. Please upload one or more PDF files "
                    "using the sidebar or attachment button, then ask your question again."
                ),
                "citations": [],
                "provider": "system",
            }

        context_blocks: list[str] = []
        citations: list[dict[str, Any]] = []
        seen_citations: set[tuple[str, int]] = set()

        for idx, match in enumerate(matches, start=1):
            filename = match["filename"]
            page = int(match["page"])
            context_blocks.append(
                f"Source: {filename} (Page {page})\n{match['text']}"
            )
            key = (filename, page)
            if key not in seen_citations:
                seen_citations.add(key)
                snippet = match["text"][:180].replace("\n", " ").strip()
                if len(match["text"]) > 180:
                    snippet += "..."
                citations.append(
                    {
                        "document_id": match["document_id"],
                        "filename": filename,
                        "page": page,
                        "score": match["score"],
                        "snippet": snippet,
                    }
                )

        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Include up to 6 recent turns for conversational continuity
        if history:
            for msg in history[-6:]:
                role = msg.get("role")
                content = msg.get("content", "")
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": content})

        user_prompt = (
            "Document Excerpts:\n"
            + "\n\n---\n\n".join(context_blocks)
            + f"\n\nUser Question: {question}"
        )
        messages.append({"role": "user", "content": user_prompt})

        answer, provider = self.llm_client.generate(messages)
        wants_citations = any(
            kw in question.lower()
            for kw in ("source", "sources", "cite", "citation", "citations", "page")
        )
        if not wants_citations:
            answer = _EXCERPT_TAG_RE.sub("", answer).strip()
        return {
            "answer": answer,
            "citations": citations,
            "provider": provider,
        }
