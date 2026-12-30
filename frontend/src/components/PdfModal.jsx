import React from "react";
import { ExternalLink, X } from "lucide-react";

export default function PdfModal({ doc, url, onClose }) {
  if (!doc) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{doc.filename}</h3>
          <div className="modal-actions">
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="modal-link-btn"
              title="Open PDF in new tab"
            >
              <ExternalLink size={15} />
              <span>Open in tab</span>
            </a>
            <button
              className="icon-btn"
              onClick={onClose}
              title="Close viewer"
              aria-label="Close viewer"
            >
              <X size={18} />
            </button>
          </div>
        </div>
        <div className="modal-body">
          <iframe src={url} title={doc.filename} className="pdf-frame" />
        </div>
      </div>
    </div>
  );
}
