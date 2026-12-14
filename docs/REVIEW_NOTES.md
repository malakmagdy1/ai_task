# Engineering review — updated Atlas edition

## Fixed in this edition

1. **LLM output boundary:** replaced keyword-only post-processing with JSON schema response (`answer`, `citations`, `supported`), strict validation, disabling Qwen3 thinking, and fail-closed behavior. Unsupported citation IDs are rejected. Older untagged reasoning cannot be safely reconstructed; flagged old messages receive a re-ask notice.
2. **Citation integrity:** citations correspond to retrieved chunks, not fabricated filenames/page numbers. Backend refuses supported answers without valid citation IDs. This does **not** establish full semantic entailment.
3. **Local latency:** eliminated an additional Ollama invocation for each conversational follow-up. Only pronoun-style follow-ups are contextualized by recent user text. Generation reuses loaded model (`keep_alive=30m`).
4. **Separation of responsibilities:** extracted document indexing/deletion/recovery and chat use cases from HTTP routes.
5. **Interrupted operations:** startup retries cleanup of documents left in `processing` or `deleting` status; vector IDs are stable per document ID/chunk index.
6. **Ready-only search:** Chroma filter now operates during retrieval, before top-k selection.
7. **React robustness:** added request timeouts, guarded stale conversation response updates, kept the React hook cleanup fix and added an error boundary.
8. **Documentation:** deleted obsolete OpenAI/cloud billing instructions, specified actual Ollama setup and honest limitations.
9. **PDF warning:** switched from deprecated `fitz` import to `pymupdf`.

## What is tested vs. not tested

- Python syntax compilation: passed locally.
- Offline PDF and model-response contract tests: passed locally.
- API/SQLite behavior: exercised with mock vector-model dependencies because Chroma and Sentence Transformers cannot be installed in this offline authoring environment.
- **Not verified here:** live Ollama `qwen3:4b` responses, actual local embedding/Chroma indexing, `npm run build`, browser end-to-end behavior. These must run on the target Windows machine.

## Recommended acceptance criteria

Run backend `pytest -q` and frontend `npm run build && npm test` on target machine. Then test the stress-test PDF with fact, amendment, follow-up, unknown, duplicate-upload, deletion/restart and citation cases. Examine terminal traces and benchmark latency on the target CPU/GPU. Do not claim the model guarantees absence of hallucinations.
