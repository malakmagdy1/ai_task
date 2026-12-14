# Architecture and engineering decisions

## Scope

A local, single-user RAG assessment, not a production multi-tenant service. Key quality properties: clear boundaries, no fabrication when retrieval is weak, traceable page citations, recoverable document operations and readable failure responses.

## Components

- `api/routes.py`: HTTP status mapping and request validation; does not implement retrieval/generation itself.
- `services/chat_service.py`: application use case; checks conversation/ready documents, contextualizes the query, retrieves evidence, asks LLM, validates evidence references and persists exchange in one SQLite transaction.
- `services/document_service.py`: ingestion, content hash deduplication, indexing state, deletion and startup recovery.
- `services/conversation_documents.py`: chat/document junction table and explicit attachment/detachment use cases. SQLite, Chroma and filesystem cannot participate in one transaction; compensating operations and status states are used.
- `services/llm.py`: a local Ollama HTTP adapter. Uses `think: false`, JSON schema output, strict Pydantic parsing, citations within returned evidence and refusal handling. Fails closed on invalid answers.
- `services/retrieval.py`: multilingual sentence-transformer embeddings and Chroma cosine search. Restricts search at query time to ready document IDs **belonging to the active conversation**.
- `core/database.py`: SQLite connection and sessions. SQLite is the durable conversation source of truth.
- `frontend`: React/TypeScript. The API client owns fetch timeouts and HTTP error mapping, `App.tsx` owns local UI workflow and view identity, components own source cards/error boundary.

## Data flow

1. PDF upload: validate header/extension/size, extract selectable text per page, reject unreadable content, fingerprint with SHA-256, record processing state, save original, embed page-aware chunks and upsert vectors with stable IDs, mark record ready.
2. Query: check conversation and at least one PDF attached to it, rewrite only obvious pronoun follow-ups by referencing the preceding user question; embed query and search Chroma filtered to this chat’s ready document IDs; compare cosine distance to configurable threshold.
3. No evidence: return an explicit no-answer response without LLM call.
4. With evidence: request structured result from Ollama; reject missing/invalid citation indices, unparseable or reasoning-like content; use backend chunk metadata for source cards.
5. Persist user question and assistant answer in one SQLite transaction.

## Known tradeoffs

- Query contextualization is inexpensive and deterministic; may fail on complex ellipsis or ambiguous dialogue. LLM rewriting can be introduced behind a separate adapter if evaluation proves a need.
- Top-k=4 and distance=0.45 are starting points, **not calibrated** quality thresholds.
- A cited answer can still be wrong. Reliable entailment checking would require a dedicated evaluation/verification stage and broader tests.
- Ollama runs locally without per-token API charges but demands local memory/CPU; first model loading and embedding-model download can be slow.
- Single-process local development is intended. Race-free cross-process document ingestion, full observability and public security controls are not included.

## Upgrade and isolation model

`conversation_documents(conversation_id, document_id)` has a composite primary key and foreign keys. A single indexed PDF may be attached to multiple conversations, avoiding duplicate embeddings, but search only includes document IDs linked to the current `conversation_id`. Old PDFs remain unassigned until explicitly attached. Detachment removes only the association, not the physical PDF or vector index. This prevents accidental loss of shared data and preserves earlier uploads.
