const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:5000"
).replace(/\/+$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (!response.ok) {
    const message =
      (data && data.error) || `Request failed with status ${response.status}`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  getHealth: () => request("/api/health"),

  // Documents
  listDocuments: () => request("/api/documents"),
  uploadDocuments: (files) => {
    const formData = new FormData();
    Array.from(files).forEach((file) => formData.append("files", file));
    return request("/api/documents/upload", {
      method: "POST",
      body: formData,
    });
  },
  deleteDocument: (docId) =>
    request(`/api/documents/${docId}`, { method: "DELETE" }),
  getDocumentUrl: (docId) => `${API_BASE}/api/documents/${docId}/file`,

  // Sessions
  listSessions: () => request("/api/sessions"),
  createSession: (title = "New Chat") =>
    request("/api/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
  getSession: (sessionId) => request(`/api/sessions/${sessionId}`),
  renameSession: (sessionId, title) =>
    request(`/api/sessions/${sessionId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
  deleteSession: (sessionId) =>
    request(`/api/sessions/${sessionId}`, { method: "DELETE" }),
  clearSessionMessages: (sessionId) =>
    request(`/api/sessions/${sessionId}/messages`, { method: "DELETE" }),

  // Chat
  askQuestion: ({ sessionId, question, provider }) =>
    request("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId || null,
        question,
        provider: provider || null,
      }),
    }),
};
