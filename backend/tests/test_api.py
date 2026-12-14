from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.services import llm


def test_health(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, 'general_chat', lambda *_args: 'Hello!')
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    with TestClient(app) as client:
        assert client.get('/health').json() == {'status': 'ok'}
        conversation = client.post('/api/conversations')
        assert conversation.status_code == 201
        cid = conversation.json()['id']
        assert client.get(f'/api/conversations/{cid}').json()['messages'] == []
        response = client.post('/api/chat', json={'conversation_id': cid, 'question': 'Hello'})
        assert response.status_code == 200
    get_settings.cache_clear()


def test_non_pdf_rejected(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    with TestClient(app) as client:
        response = client.post('/api/documents', files={'file': ('notes.txt', b'hello', 'text/plain')})
        assert response.status_code == 400
        assert client.get('/api/documents').json() == []
    get_settings.cache_clear()
