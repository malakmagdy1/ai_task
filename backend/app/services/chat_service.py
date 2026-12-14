"""Conversation use cases: general chat, grounded questions, summaries and advice."""
import json
import logging
import re
import time
from uuid import uuid4

from app.core.database import db_session
from app.services import intent, llm, retrieval

log = logging.getLogger(__name__)


class MissingConversationError(ValueError):
    pass


class MissingDocumentsError(ValueError):
    pass


def _fallback(question: str) -> str:
    return llm.FALLBACK_AR if re.search(r'[\u0600-\u06ff]', question) else llm.FALLBACK_EN


def _needs_pdf(question: str) -> str:
    if re.search(r'[\u0600-\u06ff]', question):
        return 'ارفع ملف PDF في المحادثة دي الأول عشان أقدر أجاوبك من محتواه.'
    return 'Attach a PDF to this chat first, so I can answer using its contents.'


def _recent_history(db, conversation_id: str) -> list[dict]:
    return [dict(row) for row in db.execute(
        'SELECT role,content FROM messages WHERE conversation_id=? ORDER BY rowid DESC LIMIT 6',
        (conversation_id,),
    )][::-1]


def _generate_document_answer(question: str, history: list[dict], mode: intent.ChatIntent, conversation_id: str):
    if mode in (intent.ChatIntent.SUMMARY, intent.ChatIntent.RECOMMENDATIONS):
        excerpts = retrieval.overview(conversation_id)
        # A recommendation about a specific topic benefits from topic-focused context.
        if mode == intent.ChatIntent.RECOMMENDATIONS:
            query = llm.rewrite_question(question, history)
            topic = retrieval.search(query, conversation_id=conversation_id)
            ids = {chunk['chunk_id'] for chunk in topic}
            excerpts = topic + [chunk for chunk in excerpts if chunk['chunk_id'] not in ids]
            excerpts = excerpts[:12]
    else:
        query = llm.rewrite_question(question, history)
        excerpts = retrieval.search(query, conversation_id=conversation_id)
    if not excerpts:
        return _fallback(question), []
    output = (llm.generate(question, excerpts) if mode == intent.ChatIntent.DOCUMENT_QUESTION
              else llm.generate(question, excerpts, task=mode.value))
    if not output.supported:
        return _fallback(question), []
    cited_sources = [excerpts[index - 1] for index in output.citations]
    answer = output.text + ' ' + ' '.join(f'[{index}]' for index in output.citations)
    return answer, cited_sources


def send(conversation_id: str, question: str) -> dict:
    with db_session() as db:
        if not db.execute('SELECT 1 FROM conversations WHERE id=?', (conversation_id,)).fetchone():
            raise MissingConversationError()
        has_documents = bool(db.execute('''
            SELECT 1 FROM documents d JOIN conversation_documents cd ON cd.document_id=d.id
            WHERE d.status='ready' AND cd.conversation_id=? LIMIT 1
        ''', (conversation_id,)).fetchone())
        history = _recent_history(db, conversation_id)

    started = time.perf_counter()
    mode = intent.classify(question, has_documents=has_documents)
    sources: list[dict] = []
    if mode == intent.ChatIntent.GENERAL:
        response = llm.general_chat(question, history)
    elif not has_documents:
        response = _needs_pdf(question)
    else:
        response, sources = _generate_document_answer(question, history, mode, conversation_id)
    log.info('Chat mode=%s completed in %.2fs; sources=%d', mode.value, time.perf_counter() - started, len(sources))

    # Persist only after a successful generation, keeping each user/assistant pair atomic.
    with db_session() as db:
        for role, content, citations in [('user', question, []), ('assistant', response, sources)]:
            db.execute(
                'INSERT INTO messages(id,conversation_id,role,content,sources_json) VALUES(?,?,?,?,?)',
                (str(uuid4()), conversation_id, role, content, json.dumps(citations)),
            )
    return {'answer': response, 'sources': sources, 'conversation_id': conversation_id}
