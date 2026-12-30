import React, { useEffect, useRef } from "react";
import { BookOpen, Sparkles } from "lucide-react";
import MessageBubble from "./MessageBubble";

const SUGGESTED_QUESTIONS = [
  "Summarize the key takeaways from the uploaded documents.",
  "What are the main definitions, metrics, or dates mentioned?",
  "List any action items, requirements, or recommendations.",
  "Compare the main topics covered across the PDFs.",
];

export default function ChatArea({
  messages,
  loading,
  documentsCount,
  onSelectSuggestion,
  onOpenCitation,
}) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  if (messages.length === 0 && !loading) {
    return (
      <div className="chat-area empty-state">
        <div className="welcome-card">
          <div className="welcome-icon">
            <Sparkles size={26} />
          </div>
          <h2>Ask anything about your PDFs</h2>
          <p className="welcome-desc">
            {documentsCount > 0
              ? `You have ${documentsCount} PDF${
                  documentsCount > 1 ? "s" : ""
                } indexed. Ask a question below and get answers with exact page citations.`
              : "Upload one or more PDF documents using the sidebar or the attachment button below to start chatting."}
          </p>

          <div className="suggestions-grid">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                className="suggestion-card"
                onClick={() => onSelectSuggestion(q)}
              >
                <BookOpen size={15} className="suggestion-icon" />
                <span>{q}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-area">
      <div className="messages-container">
        {messages.map((msg) => (
          <MessageBubble
            key={msg.id}
            message={msg}
            onOpenCitation={onOpenCitation}
          />
        ))}

        {loading && (
          <div className="message-row assistant">
            <div className="message-inner">
              <div className="avatar bot-avatar">
                <Sparkles size={16} />
              </div>
              <div className="message-body">
                <div className="typing-indicator">
                  <span />
                  <span />
                  <span />
                  <small>Searching documents &amp; generating cited answer...</small>
                </div>
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
