"""Behavioral coverage for ordinary chat, summaries and evidence-based advice."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.core.database import db_session
from app.services import llm, retrieval, intent


@pytest.fixture
def client(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    with TestClient(app) as instance:
        yield instance
    get_settings.cache_clear()


def _chat_with_pdf(client):
    chat_id = client.post('/api/conversations').json()['id']
    with db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES('doc','policy.pdf','hash','ready',4)")
        db.execute('INSERT INTO conversation_documents(conversation_id,document_id) VALUES(?,?)', (chat_id, 'doc'))
    return chat_id


def test_general_chat_without_documents_creates_conversation_and_no_sources(client, monkeypatch):
    monkeypatch.setattr(llm, 'general_chat', lambda question, history: 'Hello!')
    cid = client.post('/api/conversations').json()['id']
    response = client.post('/api/chat', json={'conversation_id': cid, 'question': 'hi'})
    assert response.status_code == 200
    assert response.json()['answer'] == 'Hello!'
    assert response.json()['sources'] == []
    assert len(client.get(f'/api/conversations/{cid}').json()['messages']) == 2


def test_document_request_without_attachment_asks_for_file_not_an_invented_answer(client, monkeypatch):
    monkeypatch.setattr(llm, 'general_chat', lambda *args: pytest.fail('Should not call LLM'))
    cid = client.post('/api/conversations').json()['id']
    response = client.post('/api/chat', json={'conversation_id': cid, 'question': 'Summarize my PDF'})
    assert response.status_code == 200
    assert 'Attach a PDF' in response.json()['answer']
    assert response.json()['sources'] == []


def test_pdf_summary_uses_page_coverage_and_citations(client, monkeypatch):
    cid = _chat_with_pdf(client)
    samples = [{'chunk_id':'doc:1','document_id':'doc','filename':'policy.pdf','page':2,
                'snippet':'Employee leave has 21 days.', 'distance':0.0}]
    monkeypatch.setattr(retrieval, 'overview', lambda *_args, **_kwargs: samples)
    monkeypatch.setattr(llm, 'generate', lambda _q, _s, **kwargs: llm.AnswerResult('Leave is 21 days', [1], True))
    response = client.post('/api/chat', json={'conversation_id': cid, 'question': 'Give me a summary of the file'})
    assert response.status_code == 200
    assert response.json()['sources'][0]['page'] == 2
    assert '21 days' in response.json()['answer']


def test_recommendations_use_uploaded_pdf_and_show_sources(client, monkeypatch):
    cid = _chat_with_pdf(client)
    snippets = [{'chunk_id':'doc:0','document_id':'doc','filename':'policy.pdf','page':1,
                 'snippet':'Vacation approval requires manual review.', 'distance':0.12}]
    monkeypatch.setattr(retrieval, 'overview', lambda *_args, **_kwargs: snippets)
    monkeypatch.setattr(retrieval, 'search', lambda *_args, **_kwargs: snippets)
    calls = []
    def answer(_question, evidence, **kwargs):
        calls.append((kwargs['task'], evidence))
        return llm.AnswerResult('Suggestion: digitize the approval workflow', [1], True)
    monkeypatch.setattr(llm, 'generate', answer)
    response = client.post('/api/chat', json={'conversation_id': cid, 'question': 'Give recommendations based on my PDF'})
    assert response.status_code == 200
    assert calls[0][0] == 'recommendations'
    assert response.json()['sources'][0]['filename'] == 'policy.pdf'


def test_greeting_with_pdf_is_general_not_grounded(client, monkeypatch):
    cid = _chat_with_pdf(client)
    monkeypatch.setattr(llm, 'general_chat', lambda *_args: 'Hi there!')
    monkeypatch.setattr(retrieval, 'search', lambda *_args, **_kwargs: pytest.fail('Must not retrieve'))
    result = client.post('/api/chat', json={'conversation_id':cid,'question':'hello'})
    assert result.json()['answer'] == 'Hi there!'
    assert result.json()['sources'] == []


@pytest.mark.parametrize('question,mode', [
    ('hello', intent.ChatIntent.GENERAL),
    ('summarize what you found in the file', intent.ChatIntent.SUMMARY),
    ('give recommendations', intent.ChatIntent.RECOMMENDATIONS),
    ('annual leave entitlement?', intent.ChatIntent.DOCUMENT_QUESTION),
])
def test_intent_classification_with_docs(question, mode):
    assert intent.classify(question, has_documents=True) == mode


def test_overview_samples_distant_pages_instead_of_similarity_cutoff(client, monkeypatch):
    _chat_with_pdf(client)
    class Store:
        def count(self): return 10
        def get(self, **_kwargs):
            return {
                'ids': [f'doc:{n}' for n in range(10)],
                'metadatas': [{'document_id': 'doc', 'filename':'policy.pdf', 'page':n+1} for n in range(10)],
                'documents': [f'Policy section {n}' for n in range(10)]
            }
    monkeypatch.setattr(retrieval, 'collection', lambda: Store())
    cid = client.get('/api/conversations').json()[0]['id']
    excerpts = retrieval.overview(cid, max_chunks=4)
    assert [row['page'] for row in excerpts] == [1, 4, 7, 10]


def test_general_model_request_has_no_pdf_citations(monkeypatch):
    import json
    class FakeHTTP:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
    captured = {}
    def fake_urlopen(request, timeout):
        captured.update(json.loads(request.data))
        return FakeHTTP()
    monkeypatch.setattr(llm, 'urlopen', fake_urlopen)
    monkeypatch.setattr(llm.json, 'load', lambda *_args: {'message': {'content': '{"answer":"I recommend starting with a simple test."}'}})
    reply = llm.general_chat('What do you recommend?', [])
    assert reply.startswith('I recommend')
    assert captured['think'] is False
    assert captured['format']['required'] == ['answer']
