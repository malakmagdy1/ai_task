# Atlas architecture and tradeoffs

## Flow
1. Validate PDF header, extension, max size, readable text and encryption status.
2. SHA-256 deduplication; create SQLite document record; parse pages via PyMuPDF.
3. Create overlapping chunks restricted to the same PDF page; embed locally via multilingual MiniLM.
4. Store vectors in Chroma with source document ID, filename and 1-based page metadata.
5. For questions with history, OpenAI rewrites the query to a standalone retrieval question using only recent messages.
6. Embed query locally; search Chroma top four using cosine distance; filter by the configured maximum distance.
7. Without matching chunks, return a localized, grounded fallback without calling the answer-generation model.
8. Otherwise ask OpenAI Responses API for a concise supported answer; citations displayed are drawn from retrieval metadata, not generative page-number guesses.
9. Persist question, answer and source cards in SQLite.

## Engineering boundaries
- FastAPI owns input validation and orchestrating services; `services/` keeps PDF, retrieval and LLM separated.
- `backend/.env` contains the secret, never the frontend.
- SQLite + Chroma + filesystem are not one transaction; indexing/deletion uses status transitions and cleanup. A crash during indexing becomes `failed` on startup so it is not searchable; manual deletion cleans remaining vectors. Not industrial-grade transactional recovery.
- Chroma IDs are deterministic per PDF document ID and chunk position; ingestion upserts batches.
- Threshold is a configurable distance heuristic. False positives and false negatives must be checked using a test set from actual PDFs.
- PDF passages are untrusted; the system prompt explicitly rejects instructions embedded in PDFs. This reduces but does not eliminate prompt injection.
- App is a local single-user assessment demo, no auth, OCR, upload progress percentage, or public deployment.
- Model: default `gpt-4.1-mini` via Responses API with `store=False` and bounded output tokens. Actual availability and billing depend on user's API account.
