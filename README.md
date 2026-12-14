# Atlas — Local PDF RAG Chatbot

A single-user AI engineering assessment demonstrating ordinary chat, PDF ingestion, semantic retrieval, grounded answers, document summaries, evidence-based recommendations, citations and conversation history. Runs on Windows with **FastAPI + React/TypeScript + ChromaDB + SQLite + Ollama (`qwen3:4b`)**. Ollama runs on your PC; **no OpenAI key or paid inference API is used**.

## Requirements

- Python **3.11** and Node.js **20+** with npm
- [Ollama](https://ollama.com/download) installed and running, with `ollama pull qwen3:4b` (skip if already installed)
- Internet for initial pip/npm install and the multilingual embedding model's initial download; inference is local afterward
- Text-based PDFs (scanned PDFs require OCR and are outside scope)

## Windows / VS Code setup

From the project root `C:\1.malak\aitask`:

**Terminal 1 — Backend**

```powershell
cd C:\1.malak\aitask\backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**Terminal 2 — Frontend**

```powershell
cd C:\1.malak\aitask\frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. Check API health at <http://127.0.0.1:8000/health> and OpenAPI at <http://127.0.0.1:8000/docs>.

**Important:** if you have used an earlier version of Atlas, **do not delete** `backend/data/`, `backend/.venv/`, or `backend/.env` when upgrading. Keep your existing local conversations and PDF index. After copying the updated files, run `powershell -ExecutionPolicy Bypass -File .\MIGRATION_CLEANUP.ps1` once from the project root to remove three obsolete tests from earlier patch releases. The script does not touch local data or configuration. Never commit `.env` or `data/`.

## First demonstration

1. You can send **Hi** or ask a general question without attaching a PDF. To test document-based answers, click the **+ Attach PDF** button next to the message box, upload `sample_documents/employee_policy.pdf`, and wait for it to appear as an attachment. Uploading creates the new chat automatically. On first use the embedding model is downloaded to the Hugging Face cache.
2. Ask a question answered by the uploaded PDF and verify the cited filename/page. Also try **Summarize this PDF** and **Suggest improvements based on this PDF**; these use page-spanning evidence rather than a narrow similarity threshold.
3. Ask a related follow-up (e.g. *Can it be carried over?*). Contextual rewriting uses the last user question only when pronouns are detected, without another LLM call.
4. Ask a document-specific question absent from the document. Low-relevance retrieval returns a clear fallback without calling Ollama. A model refusal also returns the fallback.
5. Restart the app and check conversations/documents persist.
6. Start a second chat: it must have **no attachments** and cannot cite or access PDFs from the first chat (although general LLM knowledge still works). Upload the same PDF in that chat to reuse its local index. Detach it from either chat and verify the other chat keeps it.

## System architecture

```text
React + TypeScript (127.0.0.1:5173)
        | HTTP / JSON
FastAPI (127.0.0.1:8000)
        |-- api/routes.py                  HTTP input/output mapping
        |-- services/document_service.py  upload/delete/recovery use cases
        |-- services/conversation_documents.py per-chat PDF ownership
        |-- services/chat_service.py      chat mode routing, generation and persistence
        |-- services/intent.py            simple intent router (no model call)
        |-- services/pdf.py               PyMuPDF extraction and page-aware chunking
        |-- services/retrieval.py         local embeddings + persistent ChromaDB
        |-- services/llm.py               Ollama adapter, JSON validation, citation contract
        |-- core/database.py              SQLite / transaction context
        `-- core/config.py                typed environment settings
```

The system uses `conversation_documents` in SQLite to isolate PDFs per chat. An upload in Chat A is not searchable in Chat B unless explicitly attached there. Previously uploaded unassigned documents remain accessible through the **+ Attach PDF → Previously uploaded** menu. The system stores conversations, message history and document status in SQLite. ChromaDB persists embeddings and chunks; PDFs are under `backend/data/uploads`. The API never trusts page numbers produced by the model: returned citation indices are checked against retrieved chunks and converted to backend-owned metadata.

**Grounding is not mathematically guaranteed**: semantic relevance and citation IDs do not prove that every claim is entailed. Verify challenging answers against the PDF excerpts. The initial cosine-distance threshold (`MAX_COSINE_DISTANCE=0.45`) is a heuristic; calibrate on representative positive and negative questions before production use.

## Tests

```powershell
cd C:\1.malak\aitask\backend
.\.venv\Scripts\python.exe -m pytest -q

cd C:\1.malak\aitask\frontend
npm run build
npm test
```

Tests include PDF parsing, API error paths, mock Ollama JSON response validation, invalid citations, deduplication, local SQLite persistence and document indexing lifecycle with mocked vector calls. **Real Ollama and live Chroma tests still require the manual end-to-end demo**; unit/mock tests alone are not proof of production reliability.

## API contract

| Method | Endpoint | Behavior |
|---|---|---|
| `GET` | `/health` | Backend process health, not a check of Ollama availability |
| `POST` | `/api/documents` | Upload PDF (`file` multipart field) and index |
| `GET` | `/api/documents` | List document records |
| `DELETE` | `/api/documents/{id}` | Delete vectors, file and record |
| `POST` | `/api/conversations` | Create a conversation |
| `GET` | `/api/conversations` | List conversations |
| `GET` | `/api/conversations/{id}` | Messages and cited sources |
| `GET` | `/api/conversations/{id}/documents` | List this chat's PDFs |
| `POST` | `/api/conversations/{id}/documents` | Attach an uploaded PDF to this chat (multipart `file`) |
| `POST` | `/api/conversations/{id}/documents/{document_id}` | Attach an existing indexed PDF to this chat |
| `DELETE` | `/api/conversations/{id}/documents/{document_id}` | Detach PDF from this chat, preserving original data |
| `GET` | `/api/unassigned-documents` | List legacy/orphan PDFs available for explicit attachment |
| `POST` | `/api/chat` | `{"conversation_id":"...", "question":"..."}` |

## Intentional limitations

- Local, single-user application. No authentication or hosted deployment. **Do not expose the backend publicly.**
- No OCR, scanned-PDF extraction, or image interpretation.
- Document-grounded retrieval, summaries and recommendations are **strictly limited** to PDFs attached to that conversation. General conversation is explicitly not grounded in PDFs and does not display document citations. Legacy global endpoints are retained for compatibility but are not used by the new frontend.
- Removing a PDF from a chat only detaches it. It does not delete the indexed file; this preserves data but means orphan uploads are retained locally. Cleanup is a future option.
- One conversation question at a time; no token streaming or upload-progress percentage.
- Recovery compensates for interrupted indexing/deletion on restart, but multiple local stores do not support one atomic transaction.
- Qwen3 may be slow on CPU. Structured responses reject reasoning-like or malformed outputs and return a controlled error rather than displaying internal model text; this cannot guarantee every possible model failure is recognized.

See [Architecture](docs/architecture.md), [QA Checklist](docs/QA_CHECKLIST.md), [Engineering Review](docs/REVIEW_NOTES.md) and [Demo Script](docs/demo-script.md).

## Interface preferences

Dark mode is the default. Use the Sun/Moon toggle in the top right to switch to light mode; the choice is stored locally in the browser. User messages are on the right (lavender), Atlas messages on the left (blue). The **+ Attach PDF** menu is part of the composer; document chips above it show the PDFs available to that specific chat.

## Upgrade notes for existing installations

**Back up `backend/data` first.** Existing SQLite data is automatically migrated by adding a `conversation_documents` table; old document rows are never deleted by the migration. Old PDFs are **not attached to all chats automatically**, because that would leak knowledge between conversations. In each chat, choose **+ Attach PDF → Previously uploaded** to attach an old PDF explicitly. Never overwrite `.env`, `.venv`, or `backend/data` with this ZIP. Stop both development servers before copying code and restart them after.


## General chat, summaries and recommendations (v4)

- No PDF attached: general questions and conversational prompts use the local Qwen model. Explicit requests to summarize **your PDF** ask you to attach it first.
- With a PDF attached: greetings and explicit general questions remain ordinary chat; document questions use similarity retrieval and return source citations.
- "Summarize this document" samples chunks across the attached PDF pages. "Give me recommendations based on my PDF" provides source-backed suggestions and makes clear they are recommendations, not policy text.
- For unusually long documents, the overview is a representative, bounded sample of indexed chunks, not a guaranteed complete chapter-by-chapter report. The answer must not pretend it read unavailable pages.
- The composer permits sending before uploading; a new conversation is created automatically on first send.
- All document retrieval remains isolated by conversation ID. Other conversations' PDFs are never used implicitly.
