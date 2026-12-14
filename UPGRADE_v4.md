# Atlas v4 — General Chat, PDF Summaries & Recommendations

This update adds three paths while retaining v3's dark/light theme and per-conversation PDF isolation:

1. **General chat**: chat before attaching a PDF, or send greetings while a PDF is attached. These answers come from local Ollama and have no PDF citation.
2. **PDF question and answer**: factual PDF questions still use Chroma similarity search, relevance threshold and verified source indexes.
3. **PDF summaries and recommendations**: summaries and PDF-based suggestions use representative chunks across the pages, avoiding the low-similarity fallback for broad queries. Recommendations are labeled as suggestions based on cited evidence, not as official policy.

## Upgrade without losing data

1. Stop both terminals with Ctrl+C.
2. Back up `backend/data` and keep `backend/.env` and `backend/.venv` unchanged.
3. Copy the source folders from this ZIP over the existing files in `C:\1.malak\aitask`.
4. Run the commands below from their respective directories.

```powershell
cd C:\1.malak\aitask\backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open a second VS Code terminal:

```powershell
cd C:\1.malak\aitask\frontend
npm run build
npm test
npm run dev
```

## Manual acceptance checks

- Open **New chat**, type `hi`, and send **without uploading a PDF**. The button should be enabled and the local model should reply normally, without document citations.
- In that chat, attach `Northstar_RAG_Stress_Test.pdf`, then ask `What is the annual leave entitlement for an employee with 3 completed years of service?`. Verify **21 working days**, **page 2**, and source attachment.
- Ask `Summarize the key policies in this PDF`. Expect a source-backed, concise overview rather than “not found”.
- Ask `What improvements or recommendations would you suggest based on this document?`. Expect recommendations and evidence citations; these are suggestions, not policies.
- Ask for information absent from the PDF and verify a grounded refusal. Do not assume unsupported facts.
- Open another chat with no PDF. It must not retrieve snippets from the previous chat.
- Verify the previous chat and PDF remain after restarting the app.

## Testing notes

Backend tests run with mocked Chroma / embedding / Ollama interfaces when real dependencies are not available. **Real Ollama outputs, live vector search, frontend production build and browser interaction must be validated on your Windows machine.** No API key or Docker is needed for the local setup. Broad summaries sample indexed chunks (bounded by a 12-chunk context window); they are not guaranteed to cover every clause in a very long PDF.
