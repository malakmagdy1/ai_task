"""Thin HTTP adapter. Domain workflows live in service modules."""
from pathlib import Path
from uuid import uuid4
import json
import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.database import db_session
from app.services import chat_service, document_service, llm, retrieval
from app.services.pdf import PDFValidationError

router = APIRouter()
log = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    conversation_id: str
    question: str = Field(min_length=1, max_length=2000)


def row_document(row):
    return {key: row[key] for key in ('id', 'filename', 'status', 'pages', 'error', 'created_at')}


@router.get('/health')
def health():
    return {'status': 'ok'}


@router.get('/api/documents')
def documents():
    with db_session() as db:
        return [row_document(row) for row in db.execute('SELECT * FROM documents ORDER BY created_at DESC')]


@router.post('/api/documents', status_code=201)
async def upload(file: UploadFile = File(...)):
    name = Path(file.filename or 'document.pdf').name
    if not name.lower().endswith('.pdf'):
        raise HTTPException(400, 'Only PDF files are allowed.')
    size_limit = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(size_limit + 1)
    if len(content) > size_limit:
        raise HTTPException(413, f'PDF exceeds the {get_settings().max_upload_mb} MB limit.')
    if not content.startswith(b'%PDF-'):
        raise HTTPException(400, 'The uploaded file is not a valid PDF.')
    try:
        return document_service.ingest(name, content)
    except PDFValidationError as exc:
        raise HTTPException(400, str(exc)) from exc
    except document_service.DuplicateDocumentError as exc:
        raise HTTPException(409, str(exc)) from exc
    except document_service.IndexingError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.delete('/api/documents/{document_id}')
def delete_document(document_id: str):
    try:
        document_service.delete(document_id)
    except document_service.DocumentNotFoundError as exc:
        raise HTTPException(404, 'Document not found.') from exc
    except Exception as exc:
        log.exception('Document deletion failed')
        raise HTTPException(503, 'Deletion interrupted. Retry or restart the backend.') from exc
    return {'deleted': True}


@router.post('/api/conversations', status_code=201)
def new_conversation():
    conversation_id = str(uuid4())
    with db_session() as db:
        db.execute('INSERT INTO conversations(id) VALUES(?)', (conversation_id,))
    return {'id': conversation_id}


@router.get('/api/conversations')
def list_conversations():
    with db_session() as db:
        return [dict(row) for row in db.execute('SELECT c.id, c.created_at, COUNT(m.id) AS messages FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id GROUP BY c.id ORDER BY c.created_at DESC')]


@router.get('/api/conversations/{conversation_id}')
def load_conversation(conversation_id: str):
    with db_session() as db:
        if not db.execute('SELECT 1 FROM conversations WHERE id=?', (conversation_id,)).fetchone():
            raise HTTPException(404, 'Conversation not found.')
        messages = [dict(row) for row in db.execute('SELECT id,role,content,sources_json,created_at FROM messages WHERE conversation_id=? ORDER BY rowid', (conversation_id,))]
    output = []
    for item in messages:
        content = llm.clean_model_output(item['content']) if item['role'] == 'assistant' else item['content']
        # Old responses may contain untagged reasoning; do not pretend it can be cleaned reliably.
        if item['role'] == 'assistant' and llm.REASONING.search(content):
            content = 'This response was created by an older model configuration. Please ask again in a new conversation.'
        output.append({k: v for k, v in item.items() if k != 'sources_json'} | {'content': content, 'sources': json.loads(item['sources_json'])})
    return {'id': conversation_id, 'messages': output}


@router.post('/api/chat')
def chat(request: ChatRequest):
    try:
        return chat_service.send(request.conversation_id, request.question.strip())
    except chat_service.MissingConversationError as exc:
        raise HTTPException(404, 'Conversation not found.') from exc
    except llm.ModelUnavailableError as exc:
        raise HTTPException(503, 'Ollama is unavailable. Check that Ollama and qwen3:4b are running.') from exc
    except llm.ModelOutputError as exc:
        log.warning('Rejected an invalid model answer: %s', exc)
        raise HTTPException(502, 'The local model returned an invalid answer. Please retry.') from exc
    except Exception as exc:
        log.exception('Chat processing failed')
        raise HTTPException(503, 'Chat service failed. Check backend logs.') from exc

# Conversation-scoped PDF endpoints. Legacy global endpoints remain for migration only.
from app.services import conversation_documents as scope  # noqa: E402
import hashlib  # noqa: E402


@router.get('/api/conversations/{conversation_id}/documents')
def chat_documents(conversation_id: str):
    try:
        return scope.documents_for(conversation_id)
    except scope.ConversationNotFound as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get('/api/unassigned-documents')
def unassigned_documents():
    """Old uploads are visible for explicit attachment, not available to chat by default."""
    return scope.legacy_documents()


@router.post('/api/conversations/{conversation_id}/documents', status_code=201)
async def chat_upload(conversation_id: str, file: UploadFile = File(...)):
    try:
        scope.ensure_conversation(conversation_id)
    except scope.ConversationNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    name = Path(file.filename or 'document.pdf').name
    if not name.lower().endswith('.pdf'):
        raise HTTPException(400, 'Only PDF files are allowed.')
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, 'PDF exceeds the upload size limit.')
    if not data.startswith(b'%PDF-'):
        raise HTTPException(400, 'The uploaded file is not a valid PDF.')
    digest = hashlib.sha256(data).hexdigest()
    with db_session() as db:
        existing = db.execute("SELECT id,status FROM documents WHERE sha256=?", (digest,)).fetchone()
    if existing:
        if existing['status'] != 'ready':
            raise HTTPException(409, 'An earlier copy is not ready. Remove it before retrying.')
        document_id = existing['id']
        is_reused = True
    else:
        try:
            created = document_service.ingest(name, data)
        except document_service.DuplicateDocumentError as exc:
            # A concurrent request already indexed the same content.
            with db_session() as db:
                duplicate = db.execute("SELECT id FROM documents WHERE sha256=? AND status='ready'", (digest,)).fetchone()
            if duplicate is None:
                raise HTTPException(409, str(exc)) from exc
            created = {'id': duplicate['id']}
        except PDFValidationError as exc:
            raise HTTPException(400, str(exc)) from exc
        except document_service.IndexingError as exc:
            raise HTTPException(503, str(exc)) from exc
        document_id = created['id']
        is_reused = False
    scope.add_document(conversation_id, document_id)
    return {'id': document_id, 'reused': is_reused}


@router.post('/api/conversations/{conversation_id}/documents/{document_id}', status_code=201)
def attach_existing(conversation_id: str, document_id: str):
    try:
        scope.add_document(conversation_id, document_id)
    except scope.ConversationNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except scope.DocumentNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    return {'id': document_id}


@router.delete('/api/conversations/{conversation_id}/documents/{document_id}')
def detach_pdf(conversation_id: str, document_id: str):
    try:
        scope.detach_document(conversation_id, document_id)
    except (scope.ConversationNotFound, scope.DocumentNotFound) as exc:
        raise HTTPException(404, str(exc)) from exc
    return {'removed': True}
