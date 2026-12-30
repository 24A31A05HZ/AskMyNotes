import React, { useCallback, useEffect, useState } from "react";
import { Eraser, Menu, Sparkles } from "lucide-react";
import { api } from "./api/client";
import Sidebar from "./components/Sidebar";
import ChatArea from "./components/ChatArea";
import ChatInput from "./components/ChatInput";
import PdfModal from "./components/PdfModal";
import "./App.css";

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(
    () => typeof window !== "undefined" && window.innerWidth >= 900
  );
  const [sidebarWidth, setSidebarWidth] = useState(290);
  const [isResizing, setIsResizing] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorBanner, setErrorBanner] = useState("");
  const [provider, setProvider] = useState("");
  const [health, setHealth] = useState(null);
  const [viewingDoc, setViewingDoc] = useState(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [healthRes, sessRes, docRes] = await Promise.all([
        api.getHealth().catch(() => null),
        api.listSessions(),
        api.listDocuments(),
      ]);
      if (healthRes) setHealth(healthRes);
      setSessions(sessRes.sessions || []);
      setDocuments(docRes.documents || []);

      if (sessRes.sessions?.length) {
        const firstId = sessRes.sessions[0].id;
        setActiveSessionId(firstId);
        const detail = await api.getSession(firstId);
        setMessages(detail.messages || []);
      }
    } catch (err) {
      setErrorBanner(
        `Could not connect to backend: ${err.message}. If hosted on a free tier, it may be waking up (10–50s).`
      );
    }
  }, []);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  useEffect(() => {
    if (!isResizing) return;

    const handleMouseMove = (e) => {
      const nextWidth = Math.min(480, Math.max(220, e.clientX));
      setSidebarWidth(nextWidth);
    };

    const handleMouseUp = () => setIsResizing(false);

    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseup", handleMouseUp);
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";

    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    };
  }, [isResizing]);

  const handleSelectSession = async (sessionId) => {
    setActiveSessionId(sessionId);
    setErrorBanner("");
    try {
      const data = await api.getSession(sessionId);
      setMessages(data.messages || []);
      if (window.innerWidth < 900) setSidebarOpen(false);
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleNewChat = async () => {
    setErrorBanner("");
    try {
      const data = await api.createSession("New Chat");
      const newSession = data.session;
      setSessions((prev) => [newSession, ...prev]);
      setActiveSessionId(newSession.id);
      setMessages([]);
      if (window.innerWidth < 900) setSidebarOpen(false);
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleRenameSession = async (sessionId, title) => {
    try {
      const data = await api.renameSession(sessionId, title);
      setSessions((prev) =>
        prev.map((s) => (s.id === sessionId ? data.session : s))
      );
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleDeleteSession = async (sessionId) => {
    try {
      await api.deleteSession(sessionId);
      const remaining = sessions.filter((s) => s.id !== sessionId);
      setSessions(remaining);
      if (activeSessionId === sessionId) {
        if (remaining.length > 0) {
          handleSelectSession(remaining[0].id);
        } else {
          setActiveSessionId(null);
          setMessages([]);
        }
      }
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleClearChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setErrorBanner("");
  };

  const handleUploadFiles = async (files) => {
    setUploading(true);
    setErrorBanner("");
    try {
      const data = await api.uploadDocuments(files);
      if (data.documents?.length) {
        setDocuments((prev) => [...data.documents, ...prev]);
      }
      if (data.errors?.length) {
        setErrorBanner(
          data.errors.map((e) => `${e.filename}: ${e.error}`).join(" | ")
        );
      }
    } catch (err) {
      setErrorBanner(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDocument = async (docId) => {
    try {
      await api.deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      if (viewingDoc?.id === docId) setViewingDoc(null);
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  const handleSend = async (overrideQuestion) => {
    const question = (overrideQuestion ?? input).trim();
    if (!question || loading) return;

    setErrorBanner("");
    if (!overrideQuestion) setInput("");

    const tempUserMsg = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: question,
      citations: [],
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setLoading(true);

    try {
      const data = await api.askQuestion({
        sessionId: activeSessionId,
        question,
        provider: provider || null,
      });

      const updatedSession = data.session;
      setActiveSessionId(updatedSession.id);
      setSessions((prev) => {
        const exists = prev.some((s) => s.id === updatedSession.id);
        if (exists) {
          return [
            updatedSession,
            ...prev.filter((s) => s.id !== updatedSession.id),
          ];
        }
        return [updatedSession, ...prev];
      });

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempUserMsg.id),
        data.user_message,
        data.assistant_message,
      ]);
    } catch (err) {
      setErrorBanner(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenCitation = (cite) => {
    const matched = documents.find((d) => d.id === cite.document_id);
    setViewingDoc(
      matched || { id: cite.document_id, filename: cite.filename }
    );
  };

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        width={sidebarWidth}
        isResizing={isResizing}
        onClose={() => setSidebarOpen(false)}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        onRenameSession={handleRenameSession}
        onDeleteSession={handleDeleteSession}
        documents={documents}
        uploading={uploading}
        onUploadFiles={handleUploadFiles}
        onViewDocument={(doc) => setViewingDoc(doc)}
        onDeleteDocument={handleDeleteDocument}
      />

      {sidebarOpen && (
        <div
          className={`sidebar-resizer ${isResizing ? "active" : ""}`}
          onMouseDown={() => setIsResizing(true)}
          title="Drag to resize sidebar"
          role="separator"
          aria-orientation="vertical"
        />
      )}

      <main className="main-panel">
        <header className="top-bar">
          <div className="top-bar-left">
            {!sidebarOpen && (
              <button
                className="icon-btn"
                onClick={() => setSidebarOpen(true)}
                title="Open sidebar"
                aria-label="Open sidebar"
              >
                <Menu size={19} />
              </button>
            )}
            <div className="top-title">
              <Sparkles size={16} className="accent-icon" />
              <span>AskMyNotes</span>
              {health?.env && (
                <span className="env-pill">{health.env}</span>
              )}
            </div>
          </div>

          <div className="top-bar-right">
            {activeSessionId && messages.length > 0 && (
              <button
                className="clear-chat-btn"
                onClick={handleClearChat}
                title="Clear current chat history"
              >
                <Eraser size={15} />
                <span>Clear</span>
              </button>
            )}
          </div>
        </header>

        {errorBanner && (
          <div className="error-banner">
            <span>{errorBanner}</span>
            <button onClick={() => setErrorBanner("")}>Dismiss</button>
          </div>
        )}

        <ChatArea
          messages={messages}
          loading={loading}
          documentsCount={documents.length}
          onSelectSuggestion={(q) => handleSend(q)}
          onOpenCitation={handleOpenCitation}
        />

        <ChatInput
          value={input}
          onChange={setInput}
          onSend={() => handleSend()}
          onUploadFiles={handleUploadFiles}
          disabled={loading}
          uploading={uploading}
        />
      </main>

      <PdfModal
        doc={viewingDoc}
        url={viewingDoc ? api.getDocumentUrl(viewingDoc.id) : ""}
        onClose={() => setViewingDoc(null)}
      />
    </div>
  );
}
