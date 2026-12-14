"""FastAPI/SQLite integration tests with mocked retrieval and Ollama.

These do not test real embeddings or Ollama quality.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.core.database import db_session
from app.services import retrieval, llm
from app.services.llm import AnswerResult, ModelOutputError
from app.services.pdf import extract_pages


@pytest.fixture
def client(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    with TestClient(app) as client:
        yield client
    get_settings.cache_clear()


def test_chat_rejects_invalid_model_output_without_persisting_a_false_answer(client, monkeypatch):
    cid = client.post('/api/conversations').json()['id']
    with db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('doc1','a.pdf','hash1','ready',1))
        db.execute('INSERT INTO conversation_documents(conversation_id,document_id) VALUES(?,?)', (cid,'doc1'))
    monkeypatch.setattr(retrieval, 'search', lambda _, **kwargs: [{'chunk_id':'doc1:0','document_id':'doc1', 'filename':'a.pdf','page':1,'snippet':'Leave 21 days','distance':0.1}])
    monkeypatch.setattr(llm, 'generate', lambda *args: (_ for _ in ()).throw(ModelOutputError('bad')))
    response = client.post('/api/chat', json={'conversation_id':cid, 'question':'How much leave?'})
    assert response.status_code == 502
    assert client.get(f'/api/conversations/{cid}').json()['messages'] == []


def test_document_upload_and_delete_use_compensating_operations(client, monkeypatch):
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), 'This is a real PDF with selectable text.')
    data = doc.tobytes()
    doc.close()
    seen = []
    monkeypatch.setattr(retrieval, 'add_chunks', lambda docid, filename, chunks: seen.append(('add', docid)))
    monkeypatch.setattr(retrieval, 'remove_document', lambda docid: seen.append(('remove', docid)))
    response = client.post('/api/documents', files={'file':('sample.pdf', data, 'application/pdf')})
    assert response.status_code == 201
    docid = response.json()['id']
    assert response.json()['status'] == 'ready'
    assert client.post('/api/documents', files={'file':('sample.pdf', data, 'application/pdf')}).status_code == 409
    assert client.delete(f'/api/documents/{docid}').status_code == 200
    assert client.get('/api/documents').json() == []
    assert seen == [('add', docid), ('remove', docid)]


def test_model_never_called_for_irrelevant_query(client, monkeypatch):
    cid = client.post('/api/conversations').json()['id']
    with db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('doc2','a.pdf','hash2','ready',1))
        db.execute('INSERT INTO conversation_documents(conversation_id,document_id) VALUES(?,?)', (cid,'doc2'))
    monkeypatch.setattr(retrieval, 'search', lambda _, **kwargs: [])
    monkeypatch.setattr(llm, 'generate', lambda *args: pytest.fail('Generation must be skipped'))
    response = client.post('/api/chat', json={'conversation_id':cid,'question':'Private phone number?'})
    assert response.status_code == 200
    assert response.json()['sources'] == []
    assert "couldn't find" in response.json()['answer']
