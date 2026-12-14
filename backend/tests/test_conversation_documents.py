"""SQLite migration and strictly conversation-scoped document access."""
from app.core.config import get_settings
from app.core.database import db_session, initialize_database
from app.services import conversation_documents as scope
import pytest


@pytest.fixture
def setup_database(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    initialize_database()
    with db_session() as db:
        db.executemany('INSERT INTO conversations(id) VALUES(?)', [('chat-a',), ('chat-b',)])
        db.executemany('INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)', [
            ('doc-a', 'a.pdf', 'hash-a', 'ready', 2),
            ('doc-b', 'b.pdf', 'hash-b', 'ready', 4),
        ])
    yield
    get_settings.cache_clear()


def test_chat_documents_isolated(setup_database):
    scope.add_document('chat-a', 'doc-a')
    scope.add_document('chat-b', 'doc-b')
    assert [row['id'] for row in scope.documents_for('chat-a')] == ['doc-a']
    assert [row['id'] for row in scope.documents_for('chat-b')] == ['doc-b']
    assert scope.legacy_documents() == []


def test_unassigned_file_preserved_and_can_be_attached(setup_database):
    assert {row['id'] for row in scope.legacy_documents()} == {'doc-a', 'doc-b'}
    scope.add_document('chat-a', 'doc-a')
    scope.detach_document('chat-a', 'doc-a')
    assert scope.documents_for('chat-a') == []
    assert {row['id'] for row in scope.legacy_documents()} == {'doc-a', 'doc-b'}
    with db_session() as db:
        assert db.execute('SELECT 1 FROM documents WHERE id=?', ('doc-a',)).fetchone()


def test_bad_conversation_fails_closed(setup_database):
    with pytest.raises(scope.ConversationNotFound):
        scope.add_document('missing-chat', 'doc-a')
