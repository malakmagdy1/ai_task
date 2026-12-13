# Atlas — PDF RAG Chatbot

A complete **local-development** AI Engineer assessment project with FastAPI, React + TypeScript, local multilingual embeddings, ChromaDB, SQLite, and the **Ollama local API**. Runs from two terminals on Windows / VS Code, without Docker or cloud hosting. **Internet is required** for Ollama requests and the first download of the embedding model.

## Features

- Upload text-based PDFs (up to 15 MB per document), validate and index them locally.
- Ask questions in English or Arabic, using evidence from your PDFs.
- Retrieve the top 4 semantically relevant PDF chunks using multilingual sentence embeddings and ChromaDB cosine distance.
- Refuse unsupported questions when retrieval scores fail the configured guard; the LLM is instructed to refuse insufficient evidence too.
- View citations with **filename, page and supporting excerpt** returned from backend metadata.
- Follow-up questions use bounded conversation history and query rewriting.
- Persistent conversations/messages and PDF records in SQLite; vector index in ChromaDB.
- Remove a document and its vector embeddings; avoid re-uploading identical PDFs using SHA-256.
- Responsive React interface with states for loading, errors, documents and chats.

### Architecture

```text
Browser (React, Vite, TypeScript) :5173
               | HTTP/JSON
               v
FastAPI (Python) :8000
  |-- PyMuPDF: extract PDF pages
  |-- Chunker: page-aware windows with overlap
  |-- Sentence Transformers: multilingual embeddings (LOCAL)
  |-- ChromaDB: persistent cosine vector search (LOCAL)
  |-- SQLite: documents, conversations, messages (LOCAL)
  `-- Ollama local API: question rewriting + answer generation (LOCAL)
```

Only retrieved PDF excerpts and bounded chat history are sent to Ollama locally; model inference does not require an external API. Uploaded PDFs, vectors and conversations otherwise remain under `backend/data/`. The UI has no Ollama credentials and never calls Ollama directly.

## Prerequisites

- Windows 10/11 and VS Code (or macOS/Linux with appropriate shell commands).
- **Python 3.11** recommended, 64-bit.
- Node.js **20.19+ or 22.12+** and npm. (Vite 6 works on modern Node.)
- Internet for installing dependencies, downloading the embedding model on the first PDF upload, and Ollama model download (if needed).
- An **Ollama installation with API billing**, separate from a ChatGPT Plus subscription.
- 8–16 GB RAM recommended; CPU-only works but the first embedding step can take a minute.

## Setup on Windows (PowerShell in VS Code)

Extract this zip's **contents** into `C:\\1.malak\\aitask` (replace an earlier incomplete Phase 1 project rather than merging conflicting files).

### Terminal 1 — backend

```powershell
cd C:\1.malak\aitask\backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env  # if .env already exists, replace outdated Ollama/OpenAI settings
code .env
```

Edit `backend/.env` and replace `replace_me` with your **actual Ollama installation** (do not share it with anyone). `OPENAI_MODEL` defaults to `gpt-4.1-mini`. If that model is unavailable on your API account, choose an available model in `.env`.

Now start the server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/health> and <http://127.0.0.1:8000/docs> (Swagger).

If `py -3.11` is not recognized, run `py --list` and install Python 3.11 or use another compatible installed version (`py -3 -m venv .venv`).

### Terminal 2 — frontend

```powershell
cd C:\1.malak\aitask\frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173> in your browser.

### Your first demo

1. Upload `sample_documents/employee_policy.pdf` in the sidebar. Wait for **Ready** (first upload downloads the embedding model and may take longer).
2. Ask: **How many days of annual leave do employees receive?** (Expected: 21 days, source page 1.)
3. Ask: **Can it be carried over?** (Follow-up should resolve "it" to annual leave; expected: up to five unused days with manager approval.)
4. Ask: **What is the office's parking policy?** (Not in the sample PDF; expected: no-answer fallback. Tune threshold if needed.)
5. Click the Sources card and inspect page number / excerpt.
6. Reload the browser or restart the backend; conversations and documents should persist.
7. Upload an invalid file and confirm a readable error.

The sample PDF contains only fictional demonstration policy information.

## Tests / quality

Run backend unit/API tests:

```powershell
cd C:\1.malak\aitask\backend
.\.venv\Scripts\python.exe -m pytest -q
```

Run frontend checks:

```powershell
cd C:\1.malak\aitask\frontend
npm run build
npm test
```

> These tests validate selected paths. The real Ollama call, live embeddings/Chroma indexing, and your Windows environment require the manual demo above. This project has **not** been end-to-end verified with a real API key in the authoring environment.

## Core routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/documents` | List uploads |
| POST | `/api/documents` | Upload/index PDF (multipart field `file`) |
| DELETE | `/api/documents/{id}` | Delete PDF, vectors and record |
| GET | `/api/conversations` | List chats |
| POST | `/api/conversations` | New chat |
| GET | `/api/conversations/{id}` | Chat messages/history |
| POST | `/api/chat` | `{ "conversation_id": "...", "question": "..." }` |

## Important decisions

**Why no LangChain?** Small services make the assessment's extraction → chunking → embedding → retrieval → generation pipeline visible and explainable. **Why two stores?** ChromaDB owns vectors; SQLite owns durable app records/history. **Why local embeddings?** No embedding API cost and multilingual support. **Why Ollama?** Reliable LLM interface matching the assessment's API requirement while keeping the app and DB local. **Why a threshold?** Avoids generating answers when retrieval is weak, though no single threshold can guarantee factual correctness. **Why source metadata?** Sources are emitted by backend retrieval rather than fabricated page numbers from the LLM.

## Limitations and troubleshooting

- **Scanned PDFs / OCR:** Not supported in this MVP. PDFs must contain selectable text. Encrypted/invalid files are rejected.
- **Threshold:** `MAX_COSINE_DISTANCE=0.45` is a *starting heuristic*, not a calibrated confidence. Cosine distance is smaller for closer matches. Test supported/unsupported questions and adjust based on actual PDFs. Irrelevant retrieval can still be misleading; verify citations manually.
- **Internet/cloud:** Ollama requires a working network connection and API billing; this is not a fully offline chatbot.
- **Backend disconnected:** Make sure Uvicorn is running on port 8000 and Vite on 5173. The backend explicitly allows both `localhost:5173` and `127.0.0.1:5173`.
- **Ollama errors:** Check `.env` key/billing/model permissions and your internet connection. API requests consume billable tokens.
- **First indexing slow:** `sentence-transformers` downloads the embedding model to a local cache at first use. Subsequent runs reuse it.
- **Interruptions:** Failed uploads can be deleted and retried. Restart marks incomplete `processing` records as failed. Recovery is intentionally basic for the 4–5 day assessment.
- **Duplicated document:** Byte-identical PDF hashes are blocked (even under a new filename). Delete the previous record to re-upload.
- **Security:** Local single-user prototype only, no authentication. Do not expose port 8000 on the public internet. Do not commit `.env`, data, or `node_modules`.
- **Source language:** Retrieval supports Arabic/English, but PDF extraction quality depends on embedded fonts and layout. Test your own documents.
- **Tests:** A unit test passing does not guarantee full integration or correct factual answers.

## Files

```text
backend/app/api/routes.py        # HTTP endpoints
backend/app/core/config.py       # environment settings
backend/app/core/database.py     # SQLite schema/session
backend/app/services/pdf.py      # parsing/chunking
backend/app/services/retrieval.py# local embeddings/Chroma
backend/app/services/llm.py      # Ollama query rewriting/answering
backend/tests/                  # tests
frontend/src/App.tsx             # chat and uploads UI
frontend/src/api.ts              # typed API calls
frontend/src/style.css           # visual design
frontend/src/App.test.tsx        # UI smoke test
sample_documents/                # fictional demo PDF

docs/architecture.md            # design decisions
 docs/demo-script.md             # presentation checklist
```

The `docs/demo-script.md` file includes an assessment-ready walk-through. You should be able to explain each design choice yourself before submitting.


## Ollama setup (updated)

This edition uses `qwen3:4b` via your local Ollama service. **No OpenAI key, payment, or cloud inference is needed.**

In VS Code PowerShell:

```powershell
ollama list
ollama run qwen3:4b
# Enter /bye to leave chat; Ollama service stays available in background on Windows
cd C:\1.malak\aitask\backend
Copy-Item .env.example .env -Force
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

With the server running, open `http://127.0.0.1:8000/health`. Start frontend in a second terminal with `cd C:\1.malak\aitask\frontend; npm install; npm run dev`. First PDF upload may download a multilingual embedding model from Hugging Face.
#   a i _ t a s k  
 