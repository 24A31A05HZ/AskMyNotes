import React, { useRef, useState } from "react";
import { Mic, MicOff, Paperclip, Send } from "lucide-react";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";

export default function ChatInput({
  value,
  onChange,
  onSend,
  onUploadFiles,
  disabled,
  uploading,
}) {
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);
  const [isDraggingOver, setIsDraggingOver] = useState(false);

  const { isSupported, isListening, speechError, toggleListening } =
    useSpeechRecognition({
      onTranscript: (transcript) => {
        const next = value ? `${value.trim()} ${transcript}` : transcript;
        onChange(next);
      },
    });

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (value.trim() && !disabled) {
        onSend();
      }
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files?.length) {
      onUploadFiles(e.target.files);
      e.target.value = "";
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!uploading && !isDraggingOver) {
      setIsDraggingOver(true);
    }
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!e.currentTarget.contains(e.relatedTarget)) {
      setIsDraggingOver(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDraggingOver(false);
    if (!uploading && e.dataTransfer?.files?.length) {
      onUploadFiles(e.dataTransfer.files);
    }
  };

  return (
    <div className="chat-input-wrapper">
      {speechError && <div className="speech-error">{speechError}</div>}

      <div
        className={`chat-input-box ${isDraggingOver ? "dragging" : ""}`}
        onDragOver={handleDragOver}
        onDragEnter={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <button
          type="button"
          className="input-icon-btn"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          title="Attach PDF(s)"
          aria-label="Attach PDF"
        >
          <Paperclip size={18} />
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          hidden
          onChange={handleFileChange}
        />

        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            uploading
              ? "Indexing PDFs..."
              : isDraggingOver
              ? "Drop PDF(s) here to upload..."
              : isListening
              ? "Listening... speak your question"
              : "Ask a question about uploaded PDFs..."
          }
          disabled={disabled}
        />

        <button
          type="button"
          className={`input-icon-btn ${isListening ? "mic-active" : ""}`}
          onClick={toggleListening}
          disabled={!isSupported || disabled}
          title={
            isSupported
              ? isListening
                ? "Stop voice input"
                : "Start voice input"
              : "Voice input requires Chrome or Edge"
          }
          aria-label="Voice input"
        >
          {isListening ? <MicOff size={18} /> : <Mic size={18} />}
        </button>

        <button
          type="button"
          className="send-btn"
          onClick={onSend}
          disabled={disabled || !value.trim()}
          title="Send question"
          aria-label="Send"
        >
          <Send size={16} />
        </button>
      </div>

      <p className="input-footnote">
        Answers are grounded in your uploaded PDFs. AskMyNotes may still make mistakes — verify citations.
      </p>
    </div>
  );
}
