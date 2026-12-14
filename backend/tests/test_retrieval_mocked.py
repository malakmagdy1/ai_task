"""Verify ready-document scoping occurs inside the vector query."""
import pytest
from app.core.config import get_settings
from app.core.database import db_session, initialize_database
from app.services import retrieval


@pytest.fixture
def test_settings(tmp_path, monkeypatch):
    get_settings.cache_clear()
    monkeypatch.setenv('DATA_DIR', str(tmp_path))
    initialize_database()
    with db_session() as db:
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('ready1','a.pdf','h1','ready',1))
        db.execute("INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)", ('processing1','b.pdf','h2','processing',1))
    yield
    get_settings.cache_clear()


def test_query_filters_ready_ids_before_top_k(test_settings, monkeypatch):
    calls = {}

    class FakeCollection:
        def count(self):
            return 10

        def query(self, **kwargs):
            calls.update(kwargs)
            return {'ids': [['ready1:0']],
                    'metadatas': [[{'document_id': 'ready1', 'filename': 'a.pdf', 'page': 1}]],
                    'documents': [['Leave is 21 days']],
                    'distances': [[0.12]]}

    class FakeEmbedding:
        def encode(self, *_args, **_kwargs):
            class Vectors:
                def tolist(self):
                    return [[0.5, 0.5]]
            return Vectors()

    monkeypatch.setattr(retrieval, 'collection', lambda: FakeCollection())
    monkeypatch.setattr(retrieval, 'embedding_model', lambda: FakeEmbedding())
    sources = retrieval.search('How much leave?')
    assert calls['where'] == {'document_id': 'ready1'}
    assert sources[0]['page'] == 1
    assert sources[0]['filename'] == 'a.pdf'


def test_distance_threshold_enforced(test_settings, monkeypatch):
    class FakeCollection:
        def count(self): return 1
        def query(self, **kwargs):
            return {'ids': [['ready1:0']],
                    'metadatas': [[{'document_id':'ready1','filename':'a.pdf','page':1}]],
                    'documents': [['Unrelated content']],
                    'distances': [[0.95]]}

    class FakeEmbedding:
        def encode(self,*args,**kwargs):
            class V:
                def tolist(self): return [[0.1]]
            return V()

    monkeypatch.setattr(retrieval, 'collection', lambda: FakeCollection())
    monkeypatch.setattr(retrieval, 'embedding_model', lambda: FakeEmbedding())
    assert retrieval.search('Unanswerable?') == []
