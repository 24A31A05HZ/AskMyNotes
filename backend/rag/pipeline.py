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

_GREETING_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|hlo|hola|namaste|good\s+(?:morning|afternoon|evening|night)|how\s+are\s+you|what'?s\s+up|sup)\b[!?. ,]*$",
    re.IGNORECASE,
)

_THANKS_RE = re.compile(
    r"^\s*(?:thanks?(?:\s+you)?|ty|thx|ok(?:ay)?|great|awesome|cool|nice|got\s+it|bye|goodbye)\b[!?. ,]*$",
    re.IGNORECASE,
)

_APP_HELP_TOPICS: list[tuple[tuple[str, ...], str]] = [
    (
        ("upload pdf", "upload a pdf", "upload file", "upload document", "add pdf", "attach pdf", "drag and drop", "drag & drop"),
        "**How to upload PDFs in AskMyNotes:**\n"
        "- Click the **Upload** button in the **Knowledge Base** section on the left sidebar.\n"
        "- Or click the **paperclip (📎)** button in the chat box below.\n"
        "- Or **drag and drop** PDF files directly onto the chat input box.\n\n"
        "*(Text-based PDFs up to 15 MB per file are supported.)*",
    ),
    (
        ("delete chat", "delete a chat", "remove chat", "delete session", "delete conversation"),
        "**How to delete a chat:**\n"
        "1. Hover over the conversation in **Chat History** on the left sidebar.\n"
        "2. Click the **trash icon** next to the chat title.\n"
        "3. Click the **checkmark (✓)** to confirm deletion.",
    ),
    (
        ("rename chat", "rename a chat", "edit chat", "change chat title", "change title"),
        "**How to rename a chat:**\n"
        "1. Hover over the conversation in **Chat History** on the left sidebar.\n"
        "2. Click the **pencil icon** next to the chat title.\n"
        "3. Type the new name and press **Enter** or click the **checkmark (✓)**.",
    ),
    (
        ("clear chat", "new chat", "start over", "reset chat"),
        "**How to start a new chat or clear the view:**\n"
        "- Click **+ New Chat** in the top-left sidebar to start a fresh conversation.\n"
        "- Or click **Clear** in the top-right header to clear the active chat view.",
    ),
    (
        ("delete pdf", "remove pdf", "delete document", "remove document", "view pdf", "open pdf"),
        "**How to view or delete uploaded PDFs:**\n"
        "- In the **Knowledge Base** section on the left sidebar:\n"
        "  - Click the **eye icon** to open the PDF in the built-in viewer.\n"
        "  - Click the **trash icon** and confirm with the **checkmark (✓)** to remove it.",
    ),
    (
        ("voice input", "microphone", "mic ", "speak", "voice to text"),
        "**How to use voice input:**\n"
        "- Click the **microphone icon** in the bottom chat box and speak your question.\n"
        "- *(Voice input uses your browser's Web Speech API and works best in Chrome or Edge.)*",
    ),
    (
        ("citation", "citations", "sources", "page number"),
        "**How citations & sources work:**\n"
        "- Click **Sources (N)** below any assistant response to view the exact PDF names and page numbers used.\n"
        "- Click any source chip to open that PDF in the viewer.",
    ),
]

_APP_OVERVIEW = (
    "**AskMyNotes** is an AI PDF Assistant that answers questions strictly from your uploaded PDFs with page citations.\n\n"
    "**Available options:**\n"
    "- **Upload PDFs**: Use **Upload** in the Knowledge Base, the **paperclip (📎)** button, or **drag & drop** onto the chat box.\n"
    "- **View / Delete PDFs**: Use the **eye** or **trash** icons in the **Knowledge Base**.\n"
    "- **Manage Chats**: Use **+ New Chat**, **Rename** (pencil), **Delete** (trash), or **Clear** (top-right).\n"
    "- **Sources & Voice**: Click **Sources** under any answer for page citations, or use the **microphone** button for voice input."
)


def _match_greeting_or_app_help(question: str, has_documents: bool) -> Optional[str]:
    """Handle basic greetings and AskMyNotes UI/usage questions without calling the LLM."""
    q = question.strip()
    q_lower = q.lower()

    if _GREETING_RE.match(q):
        if has_documents:
            return (
                "Hello! I'm **AskMyNotes**. Your PDFs are indexed and ready — "
                "ask me any question about your uploaded documents!"
            )
        return (
            "Hello! I'm **AskMyNotes**. Upload one or more PDFs, "
            "and ask me anything about them."
        )

    if _THANKS_RE.match(q):
        return "You're welcome! Let me know if you have any more questions about your notes."

    for keywords, reply in _APP_HELP_TOPICS:
        if any(kw in q_lower for kw in keywords):
            return reply

    if any(
        phrase in q_lower
        for phrase in (
            "about askmynotes",
            "what is askmynotes",
            "what can you do",
            "how does askmynotes work",
            "how do you work",
            "how to use askmynotes",
            "how to use this app",
            "options in askmynotes",
            "features of askmynotes",
        )
    ):
        return _APP_OVERVIEW

    return None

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

        quick_reply = _match_greeting_or_app_help(
            question, has_documents=bool(matches)
        )
        if quick_reply is not None:
            return {
                "answer": quick_reply,
                "citations": [],
                "provider": "system",
            }

        if not matches:
            return {
                "answer": (
                    "No documents are currently indexed. Please upload one or more PDFs, "
                    "then ask your question again."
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
