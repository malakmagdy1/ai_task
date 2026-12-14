# Atlas v4 test suite compatibility repair

Only three test files are changed. No application code, PDFs, SQLite, Chroma, or .env files are modified.

- `frontend/src/App.test.tsx`: replaces TypeScript-invalid `delete` on a nonoptional DOM method with `Reflect.deleteProperty` when restoring a jsdom mock.
- `backend/tests/test_structured_ollama.py`: updates legacy expectations for the current structured Ollama response `{answer, citations, supported}` and current deterministic contextual rewriting. Retains explicit checks for `think:false`, malformed responses, reasoning rejection, and no assistant-reasoning history contamination.
- `backend/tests/test_thinking_cleanup.py`: distinguishes cleanup of complete tagged blocks from malformed/untagged blocks, which require validated rejection at the model adapter boundary rather than an unsafe attempt to fabricate a final answer.

These fixes address test incompatibilities. They do NOT prove the real Ollama model or a complete RAG flow is correct.

Steps (PowerShell):
1. Extract this ZIP and copy its `frontend` and `backend` folders into `C:\1.malak\aitask`, replacing only same-name test files.
2. From `C:\1.malak\aitask\frontend`: `npm run build` then `npm test`.
3. From `C:\1.malak\aitask\backend`: `.\.venv\Scripts\python.exe -m pytest -q`.

If further tests fail, inspect the exact failing assertion and current application behavior; do not delete a test solely to make it green.
