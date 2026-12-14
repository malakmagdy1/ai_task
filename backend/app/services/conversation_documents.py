"""Ownership and visibility of PDFs within a conversation workspace."""
from app.core.database import db_session


class ConversationNotFound(ValueError):
    pass


class DocumentNotFound(ValueError):
    pass


def ensure_conversation(conversation_id: str) -> None:
    with db_session() as db:
        if db.execute('SELECT 1 FROM conversations WHERE id=?', (conversation_id,)).fetchone() is None:
            raise ConversationNotFound('Conversation not found.')


def documents_for(conversation_id: str) -> list[dict]:
    ensure_conversation(conversation_id)
    with db_session() as db:
        rows = db.execute('''
            SELECT d.id,d.filename,d.status,d.pages,d.error,d.created_at
              FROM documents AS d
              JOIN conversation_documents AS cd ON cd.document_id=d.id
             WHERE cd.conversation_id=? ORDER BY d.created_at DESC
        ''', (conversation_id,)).fetchall()
        return [dict(row) for row in rows]


def add_document(conversation_id: str, document_id: str) -> None:
    ensure_conversation(conversation_id)
    with db_session() as db:
        if db.execute("SELECT 1 FROM documents WHERE id=? AND status='ready'", (document_id,)).fetchone() is None:
            raise DocumentNotFound('Document is not ready or does not exist.')
        db.execute('INSERT OR IGNORE INTO conversation_documents(conversation_id,document_id) VALUES(?,?)',
                   (conversation_id, document_id))


def detach_document(conversation_id: str, document_id: str) -> None:
    ensure_conversation(conversation_id)
    with db_session() as db:
        cursor = db.execute('DELETE FROM conversation_documents WHERE conversation_id=? AND document_id=?',
                            (conversation_id, document_id))
        if cursor.rowcount == 0:
            raise DocumentNotFound('PDF is not attached to this chat.')
    # Never remove the indexed source automatically. It may be reused in another chat,
    # and preserving uploads makes detach safe to retry without data loss.


def legacy_documents() -> list[dict]:
    """Existing/unassigned documents remain accessible for explicit attachment only."""
    with db_session() as db:
        return [dict(row) for row in db.execute('''
            SELECT d.id,d.filename,d.status,d.pages,d.error,d.created_at
              FROM documents AS d
             WHERE d.status='ready' AND NOT EXISTS (
                   SELECT 1 FROM conversation_documents cd WHERE cd.document_id=d.id)
             ORDER BY d.created_at DESC
        ''')]
