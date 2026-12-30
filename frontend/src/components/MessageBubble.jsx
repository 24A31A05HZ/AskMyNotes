import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, Check, ChevronDown, ChevronUp, Copy, FileText, User } from "lucide-react";

export default function MessageBubble({ message, onOpenCitation }) {
  const [copied, setCopied] = useState(false);
  const [showSources, setShowSources] = useState(false);
  const isUser = message.role === "user";

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard fallback ignored if blocked
    }
  };

  return (
    <div className={`message-row ${isUser ? "user" : "assistant"}`}>
      <div className="message-inner">
        <div className={`avatar ${isUser ? "user-avatar" : "bot-avatar"}`}>
          {isUser ? <User size={16} /> : <Bot size={16} />}
        </div>

        <div className="message-body">
          <div className="message-meta">
            <span className="sender-name">
              {isUser ? "You" : "AskMyNotes"}
            </span>
            {!isUser && message.provider && message.provider !== "system" && (
              <span className="provider-badge">{message.provider}</span>
            )}
          </div>

          <div className="message-content markdown-body">
            {isUser ? (
              <p>{message.content}</p>
            ) : (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {message.content}
              </ReactMarkdown>
            )}
          </div>

          {!isUser && showSources && message.citations?.length > 0 && (
            <div className="citations-bar">
              <span className="citations-label">Sources:</span>
              {message.citations.map((cite, idx) => (
                <button
                  key={`${cite.document_id}_${cite.page}_${idx}`}
                  className="citation-chip"
                  title={cite.snippet || `${cite.filename}, page ${cite.page}`}
                  onClick={() => onOpenCitation(cite)}
                >
                  <FileText size={12} />
                  <span>
                    {cite.filename} · p. {cite.page}
                  </span>
                </button>
              ))}
            </div>
          )}

          {!isUser && (
            <div className="message-actions">
              {message.citations?.length > 0 && (
                <button
                  className="copy-btn"
                  onClick={() => setShowSources((prev) => !prev)}
                  title="Toggle document sources"
                >
                  <FileText size={13} />
                  <span>Sources ({message.citations.length})</span>
                  {showSources ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </button>
              )}
              <button
                className="copy-btn"
                onClick={handleCopy}
                title="Copy response"
              >
                {copied ? <Check size={13} /> : <Copy size={13} />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
