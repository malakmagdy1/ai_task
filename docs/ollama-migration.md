# Switching from OpenAI to local Ollama

- The LLM is `qwen3:4b` via `http://127.0.0.1:11434/api/chat`.
- Question rewriting and grounded answer generation use the same local service.
- Sentence Transformers embeddings, ChromaDB, SQLite, FastAPI and React remain unchanged.
- Run `ollama list` to confirm the model. Run `ollama serve` only when the desktop Ollama service is not already running.
- Replace the previous `backend/.env` with the new `backend/.env.example` settings (save any unrelated custom settings beforehand).
- This is not yet verified end-to-end on the user's Windows PC.
