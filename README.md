# AskMyNotes — AI Document Q&A Chatbot (RAG)

AskMyNotes is a beginner-friendly, full-stack **Retrieval-Augmented Generation (RAG)** web application that lets you upload multiple PDF documents, index them locally with **ChromaDB** and HuggingFace **`all-MiniLM-L6-v2`** embeddings, and ask grounded questions with **exact PDF name and page-number citations**.

---

## Features

- **Multi-PDF Knowledge Base**: Upload, view (in-app PDF modal), and delete multiple PDF documents.
- **End-to-End RAG Pipeline**: `PyPDF` page extraction → overlapping chunking → `all-MiniLM-L6-v2` embeddings → `ChromaDB` vector search → cited LLM answer.
- **Strict Grounding & Citations**: Answers include `[Filename, p. X]` citations and explicitly admit when information is not present in the uploaded PDFs.
- **Groq LLM Integration**: Uses Groq's free-tier API with graceful handling of rate limits (`429`) and timeouts.
- **Persistent Chat Sessions**: Create, rename, delete, clear, and revisit chat sessions stored in SQLite.
- **Modern Dark UI**: ChatGPT-inspired responsive interface with collapsible sidebar, suggested questions, Markdown rendering, loading indicator, copy-response button, and bottom-fixed input.
- **Voice Input**: Built-in microphone button powered by the browser's **Web Speech API**.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React.js, JSX, JavaScript, CSS, Vite, `react-markdown`, `lucide-react` |
| **Backend** | Python 3.11+, Flask, Flask-CORS, Gunicorn |
| **LLM** | Groq Free Tier (`openai/gpt-oss-120b` or configurable via `GROQ_MODEL`) |
| **Embeddings** | HuggingFace `all-MiniLM-L6-v2` (via ChromaDB ONNX Runtime — no PyTorch required) |
| **Vector DB** | ChromaDB (`PersistentClient`) |
| **PDF Parser** | PyPDF |
| **Database** | SQLite (`sqlite3`) |
| **Voice Input** | Browser Web Speech API |

---

## Architecture

```text
PDF Upload ──▶ PyPDF (Page Extraction) ──▶ Overlapping Chunks (with page metadata)
                                                    │
                                                    ▼
User Question ──▶ all-MiniLM-L6-v2 Embeddings ──▶ ChromaDB (Top-K Retrieval)
                                                    │
                                                    ▼
Cited Markdown Answer ◀── Groq API ◀── Grounded Prompt + Context
```

---

## Project Structure

```text
AskMyNotes/
├── backend/
│   ├── app.py                  # Flask app factory, CORS, /api/health
│   ├── config.py               # Environment config (local/online, LLM keys, RAG params)
│   ├── database.py             # SQLite schema & CRUD for documents, sessions, messages
│   ├── rag/
│   │   ├── pdf_processor.py    # PyPDF extraction & overlapping chunking
│   │   ├── embeddings.py       # all-MiniLM-L6-v2 ONNX embedding loader
│   │   ├── vector_store.py     # ChromaDB wrapper (add, query, delete)
│   │   ├── llm_client.py       # Groq API client with error & timeout handling
│   │   └── pipeline.py         # End-to-end RAG query & citation builder
│   ├── routes/
│   │   ├── documents.py        # /api/documents endpoints
│   │   ├── sessions.py         # /api/sessions endpoints
│   │   └── chat.py             # /api/chat endpoint
│   ├── tests/                  # Pytest unit & integration tests
│   ├── Procfile                # Gunicorn command for Render
│   ├── render.yaml             # Render free-tier deployment blueprint
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.js       # Backend API client
│   │   ├── components/         # Sidebar, ChatArea, MessageBubble, ChatInput, PdfModal
│   │   ├── hooks/              # useSpeechRecognition.js (Web Speech API)
│   │   ├── App.jsx
│   │   └── App.css
│   ├── package.json
│   ├── vercel.json
│   └── .env.example
├── .env.example
├── .gitignore
└── README.md
```

---

## Local Setup & Execution

### 1. Get a Free API Key (No Credit Card Required)
- **Groq**: Create a free account at [console.groq.com](https://console.groq.com) and generate an API key.

### 2. Backend Setup
```bash
cd backend
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```
Edit `backend/.env` and add your `GROQ_API_KEY`.

Run the Flask server:
```bash
python app.py
```
The backend will start at `http://localhost:5000`. Verify it at `http://localhost:5000/api/health`.

### 3. Frontend Setup
Open a second terminal:
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open `http://localhost:5173` in Chrome or Edge (recommended for Web Speech API voice input).

---

## Running Tests

### Backend Tests (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend Production Build Check
```bash
cd frontend
npm run build
```

---

## Upload to GitHub

```bash
git init
git add .
git commit -m "Initial commit: AskMyNotes RAG Chatbot"
git branch -M main
git remote add origin https://github.com/<your-username>/AskMyNotes.git
git push -u origin main
```
*(Ensure `.env` files are never committed — `.gitignore` already excludes them.)*

---

## Free Online Deployment (No Credit Card Required)

### 1. Deploy Backend on Render (Free Tier)
1. Sign up at [render.com](https://render.com) with GitHub (**no credit card required**).
2. Click **New + → Web Service** and connect your `AskMyNotes` repository.
3. Configure:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120`
   - **Instance Type**: `Free`
4. Add Environment Variables:
   - `APP_ENV` = `online`
   - `DATA_DIR` = `/tmp/askmynotes_data`
   - `LLM_PROVIDER` = `groq`
   - `GROQ_API_KEY` = `<your_groq_key>`
   - `GROQ_MODEL` = `openai/gpt-oss-120b`
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app` (update after deploying Vercel)
5. Deploy and copy your Render URL (e.g., `https://askmynotes-backend.onrender.com`).

### 2. Deploy Frontend on Vercel (Hobby Free Tier)
1. Sign up at [vercel.com](https://vercel.com) with GitHub (**no credit card required**).
2. Click **Add New → Project** and import your `AskMyNotes` repository.
3. Configure:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Environment Variable**:
     - `VITE_API_BASE_URL` = `https://askmynotes-backend.onrender.com` (no trailing slash)
4. Deploy! Copy your `https://<your-app>.vercel.app` URL and set it as `CORS_ORIGINS` in Render.

---

## Free-Tier Limitations & Trade-Offs (Important)

| Service | Free Tier Limits | Limitations & Behavior |
| :--- | :--- | :--- |
| **Render (Backend)** | 512 MB RAM, 0.1 CPU, 750 hrs/month | **Sleeping**: Spins down after 15 minutes of inactivity; cold starts take **10–50 seconds**.<br>**Ephemeral Storage**: Free services have no persistent disk. Uploaded PDFs, SQLite chat history, and ChromaDB embeddings are **wiped on restart, redeploy, or sleep**. |
| **Vercel (Frontend)** | 100 GB bandwidth/month | **Non-commercial only**: Vercel Hobby is strictly for personal/educational projects. |
| **Groq API** | ~10 RPM / 100 RPD (free-tier models) | Shared organization-wide limits; exceeding returns HTTP `429`. |
| **Web Speech API** | Browser-native (free) | Supported in Chrome/Edge; requires HTTPS in production; not supported in all browsers. |
