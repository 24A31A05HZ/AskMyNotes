import React, { useRef, useState } from "react";
import {
  BookOpen,
  Check,
  Eye,
  FileText,
  MessageSquare,
  PanelLeftClose,
  Pencil,
  Plus,
  Trash2,
  Upload,
  X,
} from "lucide-react";

export default function Sidebar({
  isOpen,
  width = 290,
  isResizing = false,
  onClose,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onRenameSession,
  onDeleteSession,
  documents,
  uploading,
  onUploadFiles,
  onViewDocument,
  onDeleteDocument,
}) {
  const fileInputRef = useRef(null);
  const [editingId, setEditingId] = useState(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [confirmDeleteDocId, setConfirmDeleteDocId] = useState(null);

  const startRename = (e, session) => {
    e.stopPropagation();
    setConfirmDeleteId(null);
    setEditingId(session.id);
    setDraftTitle(session.title);
  };

  const commitRename = (e, sessionId) => {
    e?.stopPropagation();
    if (draftTitle.trim()) {
      onRenameSession(sessionId, draftTitle.trim());
    }
    setEditingId(null);
  };

  const handleFileChange = (e) => {
    if (e.target.files?.length) {
      onUploadFiles(e.target.files);
      e.target.value = "";
    }
  };

  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside
        className={`sidebar ${isOpen ? "open" : "collapsed"} ${
          isResizing ? "resizing" : ""
        }`}
        style={{
          width: `${width}px`,
          minWidth: `${width}px`,
          marginLeft: isOpen ? 0 : `-${width}px`,
        }}
      >
        <div className="sidebar-header">
          <div className="brand">
            <span className="brand-logo">
              <BookOpen size={18} />
            </span>
            <div>
              <h1 className="brand-title">AskMyNotes</h1>
              <span className="brand-subtitle">PDF Assistant</span>
            </div>
          </div>
          <button
            className="icon-btn"
            onClick={onClose}
            title="Collapse sidebar"
            aria-label="Collapse sidebar"
          >
            <PanelLeftClose size={18} />
          </button>
        </div>

        <button className="new-chat-btn" onClick={onNewChat}>
          <Plus size={16} />
          <span>New Chat</span>
        </button>

        {/* Chat Sessions */}
        <div className="sidebar-section">
          <div className="section-label">Chat History</div>
          <div className="section-list">
            {sessions.length === 0 ? (
              <p className="empty-hint">No conversations yet.</p>
            ) : (
              sessions.map((session) => (
                <div
                  key={session.id}
                  className={`list-item ${
                    session.id === activeSessionId ? "active" : ""
                  }`}
                  onClick={() => onSelectSession(session.id)}
                >
                  <MessageSquare size={15} className="item-icon" />
                  {editingId === session.id ? (
                    <div
                      className="rename-box"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="text"
                        value={draftTitle}
                        onChange={(e) => setDraftTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") commitRename(e, session.id);
                          if (e.key === "Escape") setEditingId(null);
                        }}
                        autoFocus
                      />
                      <button
                        className="icon-btn-sm"
                        onClick={(e) => commitRename(e, session.id)}
                        title="Save"
                      >
                        <Check size={14} />
                      </button>
                      <button
                        className="icon-btn-sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingId(null);
                        }}
                        title="Cancel"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ) : confirmDeleteId === session.id ? (
                    <div
                      className="delete-confirm-box"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <span className="delete-confirm-text">Delete?</span>
                      <button
                        className="icon-btn-sm danger"
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDeleteId(null);
                          onDeleteSession(session.id);
                        }}
                        title="Confirm delete"
                      >
                        <Check size={14} />
                      </button>
                      <button
                        className="icon-btn-sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDeleteId(null);
                        }}
                        title="Cancel"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ) : (
                    <>
                      <span className="item-title" title={session.title}>
                        {session.title}
                      </span>
                      <div className="item-actions">
                        <button
                          className="icon-btn-sm"
                          onClick={(e) => startRename(e, session)}
                          title="Rename chat"
                        >
                          <Pencil size={13} />
                        </button>
                        <button
                          className="icon-btn-sm danger"
                          onClick={(e) => {
                            e.stopPropagation();
                            setEditingId(null);
                            setConfirmDeleteId(session.id);
                          }}
                          title="Delete chat"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Uploaded PDFs */}
        <div className="sidebar-section documents-section">
          <div className="section-header-row">
            <span className="section-label">
              Knowledge Base ({documents.length})
            </span>
            <button
              className="upload-mini-btn"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              title="Upload PDFs"
            >
              <Upload size={13} />
              <span>{uploading ? "Indexing..." : "Upload"}</span>
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              multiple
              hidden
              onChange={handleFileChange}
            />
          </div>

          <div className="section-list">
            {documents.length === 0 ? (
              <p className="empty-hint">
                Upload PDFs to ask grounded questions with citations.
              </p>
            ) : (
              documents.map((doc) => (
                <div key={doc.id} className="doc-item">
                  <FileText size={15} className="item-icon doc-icon" />
                  {confirmDeleteDocId === doc.id ? (
                    <div className="delete-confirm-box">
                      <span className="delete-confirm-text">Delete?</span>
                      <button
                        className="icon-btn-sm danger"
                        onClick={() => {
                          setConfirmDeleteDocId(null);
                          onDeleteDocument(doc.id);
                        }}
                        title="Confirm delete PDF"
                      >
                        <Check size={14} />
                      </button>
                      <button
                        className="icon-btn-sm"
                        onClick={() => setConfirmDeleteDocId(null)}
                        title="Cancel"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="doc-meta">
                        <span className="item-title" title={doc.filename}>
                          {doc.filename}
                        </span>
                        <span className="doc-sub">
                          {doc.page_count}{" "}
                          {doc.page_count === 1 ? "page" : "pages"} ·{" "}
                          {doc.chunk_count} chunks
                        </span>
                      </div>
                      <div className="item-actions always-visible">
                        <button
                          className="icon-btn-sm"
                          onClick={() => onViewDocument(doc)}
                          title="View PDF"
                        >
                          <Eye size={14} />
                        </button>
                        <button
                          className="icon-btn-sm danger"
                          onClick={() => setConfirmDeleteDocId(doc.id)}
                          title="Delete PDF"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
