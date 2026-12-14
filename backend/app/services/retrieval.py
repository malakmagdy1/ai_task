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


def search(query: str, limit: int = 4, *, conversation_id: str | None = None) -> list[dict]:
    """Only return indexed chunks visible in the provided conversation."""
    with db_session() as db:
        if conversation_id is None:
            ready_ids = [r['id'] for r in db.execute(
                "SELECT id FROM documents WHERE status='ready'"
            )]
        else:
            ready_ids = [r['id'] for r in db.execute("""
                SELECT d.id FROM documents d
                JOIN conversation_documents cd ON cd.document_id=d.id
                WHERE d.status='ready' AND cd.conversation_id=?
            """, (conversation_id,))]
    if not ready_ids:
        return []
    store = collection()
    if store.count() == 0:
        return []
    vector = embedding_model().encode([query], normalize_embeddings=True).tolist()
    where = {'document_id': ready_ids[0]} if len(ready_ids) == 1 else {'document_id': {'$in': ready_ids}}
    result = store.query(
        query_embeddings=vector,
        n_results=min(limit, store.count()),
        where=where,
        include=['metadatas', 'documents', 'distances'],
    )
    matches = []
    for chunk_id, meta, snippet, distance in zip(
        result['ids'][0], result['metadatas'][0], result['documents'][0], result['distances'][0]
    ):
        if float(distance) <= get_settings().max_cosine_distance:
            matches.append({
                'chunk_id': chunk_id, 'document_id': meta['document_id'],
                'filename': meta['filename'], 'page': meta['page'],
                'snippet': snippet, 'distance': round(float(distance), 4),
            })
    return matches


def overview(conversation_id: str, *, max_chunks: int = 12, max_scan: int = 800) -> list[dict]:
    """Representative page-aware evidence for summaries and PDF recommendations.

    Unlike a normal semantic question, a broad summary has no single similarity
    target. Sample across document pages instead of applying a distance cutoff.
    Large collections are explicitly capped to keep local-model prompts bounded.
    """
    with db_session() as db:
        rows = db.execute('''
            SELECT d.id FROM documents d JOIN conversation_documents cd ON d.id=cd.document_id
            WHERE cd.conversation_id=? AND d.status='ready' ORDER BY d.created_at, d.id
        ''', (conversation_id,)).fetchall()
    if not rows:
        return []
    store = collection()
    if store.count() == 0:
        return []
    eligible_ids = [row['id'] for row in rows]
    where = {'document_id': eligible_ids[0]} if len(eligible_ids) == 1 else {'document_id': {'$in': eligible_ids}}
    items: list[dict] = []
    offset = 0
    while offset < max_scan:
        batch_size = min(200, max_scan - offset)
        batch = store.get(where=where, include=['metadatas', 'documents'], limit=batch_size, offset=offset)
        identifiers = batch.get('ids') or []
        if not identifiers:
            break
        for chunk_id, meta, snippet in zip(identifiers, batch['metadatas'], batch['documents']):
            items.append({
                'chunk_id': chunk_id, 'document_id': meta['document_id'],
                'filename': meta['filename'], 'page': meta['page'],
                'snippet': snippet, 'distance': None,  # broad coverage: not similarity-scored
            })
        offset += len(identifiers)
        if len(identifiers) < batch_size:
            break
    items.sort(key=lambda value: (eligible_ids.index(value['document_id']), value['page'], value['chunk_id']))
    if len(items) <= max_chunks:
        return items
    # Sample across all scanned pages rather than taking only the beginning.
    chosen = []
    seen_ids = set()
    for index in range(max_chunks):
        position = round(index * (len(items) - 1) / (max_chunks - 1))
        item = items[position]
        if item['chunk_id'] not in seen_ids:
            chosen.append(item)
            seen_ids.add(item['chunk_id'])
    return chosen
