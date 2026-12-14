# 3–5 minute technical assessment demo script

1. **Introduce:** Atlas is a local single-user PDF RAG chatbot using FastAPI, React, multilingual embeddings, ChromaDB, SQLite, and local Ollama (qwen3:4b) for generation.
2. **Architecture:** Explain extraction, page-wise overlapping chunks, same embedding model for documents and questions, cosine retrieval, grounded prompt and backend source metadata.
3. **Upload:** Add `sample_documents/employee_policy.pdf`, confirm Ready and pages in the sidebar. Mention scanned PDFs are not currently supported.
4. **Positive question:** Ask "How many days of annual leave do employees receive?" Show answer and expand source card (page 1).
5. **Follow-up:** Ask "Can it be carried over?" Explain history-aware query rewriting and fresh retrieval, not relying on earlier assistant answers as ground truth.
6. **Negative question:** Ask "What is the parking policy?" Show fallback. Explain distance threshold and its limitations.
7. **Error handling:** Upload a `.txt` file; demonstrate validation error; mention local Ollama downtime and invalid model outputs are handled.
8. **Persistence:** Reload browser, open a prior conversation, show messages and citations remain.
9. **Close:** Explain tradeoffs: local vectors and DB, local Ollama model, local embedding download, no OCR, no auth, tune threshold on real data.

## Suggested video capture
Record your screen locally while demonstrating the UI and relevant FastAPI `/docs`. Keep private documents and personal file contents off screen. Upload video separately according to evaluator's instructions.
