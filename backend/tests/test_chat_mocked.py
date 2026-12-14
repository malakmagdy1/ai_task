"""Isolated chat orchestration tests (requires backend dependencies installed)."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.api import routes


@pytest.fixture
def client(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_unknown_question_skips_answer_generation(client, monkeypatch):
    created = client.post('/api/conversations').json()['id']
    with routes.db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('testpdf','test.pdf','fakehash','ready',1))
        db.execute('INSERT INTO conversation_documents(conversation_id,document_id) VALUES(?,?)', (created,'testpdf'))
    monkeypatch.setattr(routes.retrieval, 'search', lambda q, **kwargs: [])
    monkeypatch.setattr(routes.llm, 'generate', lambda *args: pytest.fail('LLM answer must not be called'))
    result = client.post('/api/chat', json={'conversation_id': created, 'question':'Is parking free?'})
    assert result.status_code == 200
    assert "couldn't find" in result.json()['answer'].lower()
    assert result.json()['sources'] == []


def test_sources_come_from_retrieval_not_generated_pages(client, monkeypatch):
    created = client.post('/api/conversations').json()['id']
    with routes.db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('abc','example.pdf','fakehash2','ready',2))
        db.execute('INSERT INTO conversation_documents(conversation_id,document_id) VALUES(?,?)', (created,'abc'))
    retrieved = [{'chunk_id':'abc:0','document_id':'abc','filename':'example.pdf','page':2,'snippet':'Leave is 21 days','distance':0.22}]
    monkeypatch.setattr(routes.retrieval, 'search', lambda q, **kwargs: retrieved)
    monkeypatch.setattr(routes.llm, 'generate', lambda *args: routes.llm.AnswerResult('21 days', [1], True))
    result = client.post('/api/chat', json={'conversation_id':created,'question':'Leave days?'})
    assert result.status_code == 200
    assert result.json()['sources'][0]['page'] == 2
    saved = client.get(f'/api/conversations/{created}').json()
    assert len(saved['messages']) == 2
