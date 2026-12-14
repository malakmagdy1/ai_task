# Target-machine QA checklist (complete before submission)

- [ ] `python -m pytest -q` succeeds in the project's Python 3.11 virtual environment.
- [ ] `npm run build` and `npm test` succeed on Windows.
- [ ] Ollama `qwen3:4b` serves one direct short answer with `think:false`.
- [ ] Backend `/health` returns 200 and frontend shows connected state.
- [ ] Upload a valid text PDF; check `Ready`, source page count and no stale vectors.
- [ ] Ask a known factual question; verify the numeric answer and its cited **page** directly from the PDF.
- [ ] Ask a follow-up with a pronoun; check it refers to the correct previous subject.
- [ ] Ask an absent question; verify refusal, empty sources and no invented claim.
- [ ] Ask about an older policy superseded by an amendment; verify the controlling effective date.
- [ ] Upload the same PDF again; verify HTTP 409 and no duplicated indexing.
- [ ] Upload invalid PDF and scanned/image-only PDF; verify clear validation feedback.
- [ ] Delete an indexed document and restart backend; verify it is no longer returned.
- [ ] Inspect browser console: no React hook crash; extensions/favicon warnings can be assessed separately.
- [ ] Confirm answers never contain `Thinking...`, `<think>`, or 'Okay, let me tackle...' style analysis.
- [ ] Measure warm/cold answer timings from backend logs; record machine specs.
- [ ] Check no secrets, local database, PDF uploads or caches are in git staged files.
- [ ] Record working demo/video; explain architecture tradeoffs and any limitations honestly.

## Chat-specific PDFs and dark UI

- [ ] Dark theme is default on fresh browser; Sun/Moon switch persists after reload.
- [ ] User bubble is right-aligned lavender; Atlas bubble left-aligned blue.
- [ ] **+ Attach PDF** opens a menu in the composer; upload a PDF, observe its chip in the active chat.
- [ ] Start Chat B: no PDF chips and no access to Chat A's documents.
- [ ] Attach a different PDF to Chat B, verify searches cannot cite Chat A's PDF.
- [ ] Attach the same PDF to both chats; detach from A, ensure B still works.
- [ ] Old PDFs can be explicitly attached from the Previous uploads list.
- [ ] Test mobile width; modal/popover and chat remain usable.
- [ ] Run `npm run build`, `npm test`, `pytest -q` after installing dependencies.
