# Atlas sidebar simplification

This is a **frontend-only** patch based on the Lavender Sky UI version.

Changes:
- Removed the Qwen3 Local and RAG active badges from the header.
- Removed the Ollama tagline below the chat input.
- Simplified sidebar labels (New chat, Documents, Add PDF, Chats).
- Removed the redundant workspace tile and privacy line.
- Made the connection indicator shorter while preserving retry.
- Replaced repetitive conversation names with numbered chats, date, and message count.
- Constrained document and chat rows to avoid horizontal scrolling with long filenames.
- Kept upload, delete, conversation history, sources, and message functionality intact.

Copy the `frontend` folder into `C:\1.malak\aitask`, replacing matching files. This patch changes only `src/App.tsx`, `src/style.css`, and `src/App.test.tsx`. Do not overwrite the backend or local data.

Run from `frontend`:

```powershell
npm run build
npm test
npm run dev
```

The build and UI tests must be run on your machine; they were not executed in this authoring environment.
