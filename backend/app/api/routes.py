import hashlib
import time
import json
import logging
import re
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.core.database import db_session
from app.services.pdf import PDFValidationError, chunk_pages, extract_pages
from app.services import retrieval, llm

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
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(413, f'PDF exceeds the {get_settings().max_upload_mb} MB limit.')
    if not content.startswith(b'%PDF-'):
        raise HTTPException(400, 'The uploaded file is not a valid PDF.')
    digest = hashlib.sha256(content).hexdigest()
    with db_session() as db:
        duplicate = db.execute('SELECT id, status FROM documents WHERE sha256=?', (digest,)).fetchone()
        if duplicate:
            raise HTTPException(409, f'This PDF was already uploaded (status: {duplicate["status"]}).')
    try:
        pages = extract_pages(content)
    except PDFValidationError as exc:
        raise HTTPException(400, str(exc)) from exc
    chunks = chunk_pages(pages)
    document_id = str(uuid4())
    directory = get_settings().data_dir / 'uploads'
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f'{document_id}.pdf'
    with db_session() as db:
        db.execute('INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)', (document_id, name, digest, 'processing', len(pages)))
    try:
        destination.write_bytes(content)
        retrieval.add_chunks(document_id, name, chunks)
        with db_session() as db:
            db.execute('UPDATE documents SET status=? WHERE id=?', ('ready', document_id))
    except Exception as exc:
        log.exception('Indexing failed for document %s', document_id)
        try:
            retrieval.remove_document(document_id)
        except Exception:
            log.exception('Could not clean up vectors for %s', document_id)
        destination.unlink(missing_ok=True)
        with db_session() as db:
            db.execute('UPDATE documents SET status=?, error=? WHERE id=?', ('failed', 'Indexing failed. Please delete this record and retry.', document_id))
        raise HTTPException(503, 'Indexing failed. Check local embedding model installation and try again.') from exc
    return {'id': document_id, 'filename': name, 'status': 'ready', 'pages': len(pages), 'chunks': len(chunks)}


@router.delete('/api/documents/{document_id}')
def delete_document(document_id: str):
    with db_session() as db:
        row = db.execute('SELECT id FROM documents WHERE id=?', (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, 'Document not found.')
        db.execute('UPDATE documents SET status=? WHERE id=?', ('deleting', document_id))
    try:
        retrieval.remove_document(document_id)
        (get_settings().data_dir / 'uploads' / f'{document_id}.pdf').unlink(missing_ok=True)
    except Exception as exc:
        log.exception('Deletion failed')
        raise HTTPException(503, 'Deletion interrupted. Retry deleting the document.') from exc
    with db_session() as db:
        db.execute('DELETE FROM documents WHERE id=?', (document_id,))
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
        rows = db.execute('SELECT c.id, c.created_at, COUNT(m.id) AS messages FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id GROUP BY c.id ORDER BY c.created_at DESC').fetchall()
    return [dict(row) for row in rows]


@router.get('/api/conversations/{conversation_id}')
def load_conversation(conversation_id: str):
    with db_session() as db:
        if not db.execute('SELECT id FROM conversations WHERE id=?', (conversation_id,)).fetchone():
            raise HTTPException(404, 'Conversation not found.')
        messages = [dict(row) for row in db.execute('SELECT id,role,content,sources_json,created_at FROM messages WHERE conversation_id=? ORDER BY rowid', (conversation_id,))]
    return {'id': conversation_id, 'messages': [{**{k: (llm.clean_model_output(v) if k == 'content' and message['role'] == 'assistant' else v) for k, v in message.items() if k != 'sources_json'}, 'sources': json.loads(message['sources_json'])} for message in messages]}


def save_message(conversation_id: str, role: str, content: str, sources: list[dict]):
    with db_session() as db:
        db.execute('INSERT INTO messages(id,conversation_id,role,content,sources_json) VALUES(?,?,?,?,?)', (str(uuid4()), conversation_id, role, content, json.dumps(sources)))


@router.post('/api/chat')
def chat(request: ChatRequest):
    with db_session() as db:
        if not db.execute('SELECT id FROM conversations WHERE id=?', (request.conversation_id,)).fetchone():
            raise HTTPException(404, 'Conversation not found.')
        history = [dict(row) for row in db.execute('SELECT role,content FROM messages WHERE conversation_id=? ORDER BY rowid DESC LIMIT 6', (request.conversation_id,))][::-1]
        for item in history:
            if item['role'] == 'assistant':
                item['content'] = llm.clean_model_output(item['content'])
        has_documents = db.execute("SELECT EXISTS(SELECT 1 FROM documents WHERE status='ready')").fetchone()[0]
    if not has_documents:
        raise HTTPException(400, 'Upload a text-based PDF before asking questions.')
    try:
        started = time.perf_counter()
        query = llm.rewrite_question(request.question, history) if history else request.question
        log.info('Query prepared in %.1fs', time.perf_counter()-started)
        sources = retrieval.search(query)
        log.info('Retrieved %d chunks in %.1fs total', len(sources), time.perf_counter()-started)
        if not sources:
            response = 'لم أجد هذه المعلومة في المستندات المرفوعة.' if re.search(r'[\u0600-\u06ff]', request.question) else "I couldn't find that information in the uploaded documents."
        else:
            response = llm.clean_model_output(llm.answer(request.question, sources, history))
            log.info('Generated response in %.1fs total', time.perf_counter()-started)
            if not response.strip():
                raise RuntimeError('The model returned an empty response.')
            # The model may refuse even if semantic retrieval finds loosely related text.
            if "couldn't find that information" in response.lower() or 'لم أجد هذه المعلومة' in response:
                sources = []
            # Citations are only attached from retrieved metadata, never from model-generated page numbers.
            valid = set(int(n) for n in re.findall(r'\[(\d+)\]', response))
            sources = [source for i, source in enumerate(sources, 1) if i in valid] if valid else sources
    except RuntimeError as exc:
        log.warning('Model call failed: %s', type(exc).__name__)
        raise HTTPException(503, 'Local Ollama request failed. Ensure Ollama is running and qwen3:4b is installed.') from exc
    except Exception as exc:
        log.exception('Chat processing failed')
        raise HTTPException(503, 'Chat service is unavailable. Check the backend terminal.') from exc
    save_message(request.conversation_id, 'user', request.question, [])
    save_message(request.conversation_id, 'assistant', response, sources)
    return {'answer': response, 'sources': sources, 'conversation_id': request.conversation_id}
