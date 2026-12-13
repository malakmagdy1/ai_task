from functools import lru_cache
import chromadb
from sentence_transformers import SentenceTransformer
from app.core.config import get_settings
from app.core.database import db_session


@lru_cache(maxsize=1)
def embedding_model():
    # First use downloads a public model. Later runs use the local cache.
    return SentenceTransformer(get_settings().embedding_model)


@lru_cache(maxsize=1)
def collection():
    location = get_settings().data_dir / 'chroma'
    location.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(location))
    # Cosine distance: lower is closer; distance is not a confidence probability.
    return client.get_or_create_collection('pdf_chunks', metadata={'hnsw:space': 'cosine'})


def add_chunks(document_id: str, filename: str, chunks: list[tuple[int, str]]):
    if not chunks:
        return
    store = collection()
    for offset in range(0, len(chunks), 32):
        batch = chunks[offset:offset + 32]
        strings = [text for _, text in batch]
        vectors = embedding_model().encode(strings, normalize_embeddings=True).tolist()
        store.upsert(
            ids=[f'{document_id}:{offset+i}' for i in range(len(batch))],
            embeddings=vectors,
            metadatas=[{'document_id': document_id, 'filename': filename, 'page': page} for page, _ in batch],
            documents=strings,
        )


def remove_document(document_id: str):
    collection().delete(where={'document_id': document_id})


def search(query: str, limit: int = 4) -> list[dict]:
    store = collection()
    if store.count() == 0:
        return []
    vector = embedding_model().encode([query], normalize_embeddings=True).tolist()
    result = store.query(query_embeddings=vector, n_results=min(limit, store.count()), include=['metadatas', 'documents', 'distances'])
    # Only cite documents whose ingestion fully completed.
    with db_session() as db:
        ready_ids = {row['id'] for row in db.execute("SELECT id FROM documents WHERE status='ready'")}
    matches = []
    for chunk_id, meta, snippet, distance in zip(result['ids'][0], result['metadatas'][0], result['documents'][0], result['distances'][0]):
        if meta['document_id'] in ready_ids and float(distance) <= get_settings().max_cosine_distance:
            matches.append({'chunk_id': chunk_id, 'document_id': meta['document_id'], 'filename': meta['filename'], 'page': meta['page'], 'snippet': snippet, 'distance': round(float(distance), 4)})
    return matches
