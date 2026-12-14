"""HTTP-level boundaries for chat-specific documents with fake vector indexing."""
import pymupdf
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.services import retrieval, llm


def _sample_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((52, 60), 'Only the annual leave entitlement is 21 days.')
    contents = document.tobytes()
    document.close()
    return contents


def test_upload_attaches_to_one_chat_not_another(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    monkeypatch.setattr(retrieval, 'add_chunks', lambda *args: None)
    monkeypatch.setattr(retrieval, 'remove_document', lambda *args: None)
    with TestClient(app) as client:
        a = client.post('/api/conversations').json()['id']
        b = client.post('/api/conversations').json()['id']
        pdf = _sample_pdf()
        uploaded = client.post(f'/api/conversations/{a}/documents', files={'file': ('policy.pdf', pdf, 'application/pdf')})
        assert uploaded.status_code == 201, uploaded.text
        docid = uploaded.json()['id']
        assert [d['id'] for d in client.get(f'/api/conversations/{a}/documents').json()] == [docid]
        assert client.get(f'/api/conversations/{b}/documents').json() == []
        monkeypatch.setattr(llm, 'general_chat', lambda *_args: 'General answer, not based on a PDF.')
        no_doc = client.post('/api/chat', json={'conversation_id': b, 'question': 'Annual leave?'})
        assert no_doc.status_code == 200 and no_doc.json()['sources'] == []
        reused = client.post(f'/api/conversations/{b}/documents', files={'file': ('same.pdf', pdf, 'application/pdf')})
        assert reused.status_code == 201 and reused.json()['reused'] is True
        assert [d['id'] for d in client.get(f'/api/conversations/{b}/documents').json()] == [docid]
        assert client.delete(f'/api/conversations/{a}/documents/{docid}').status_code == 200
        assert client.get(f'/api/conversations/{a}/documents').json() == []
        assert [d['id'] for d in client.get(f'/api/conversations/{b}/documents').json()] == [docid]
    get_settings.cache_clear()
