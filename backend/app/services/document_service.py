"""Document use cases and cross-store compensating operations."""
import hashlib
import logging
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.database import db_session
from app.services import retrieval
from app.services.pdf import chunk_pages, extract_pages

log = logging.getLogger(__name__)


class DuplicateDocumentError(ValueError):
    pass


class IndexingError(RuntimeError):
    pass


class DocumentNotFoundError(ValueError):
    pass


def ingest(filename: str, content: bytes) -> dict:
    digest = hashlib.sha256(content).hexdigest()
    pages = extract_pages(content)
    chunks = chunk_pages(pages)
    with db_session() as db:
        if db.execute('SELECT 1 FROM documents WHERE sha256=?', (digest,)).fetchone():
            raise DuplicateDocumentError('This PDF was already uploaded.')
    document_id = str(uuid4())
    destination = get_settings().data_dir / 'uploads' / f'{document_id}.pdf'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with db_session() as db:
        db.execute('INSERT INTO documents(id,filename,sha256,status,pages) VALUES(?,?,?,?,?)',
                   (document_id, filename, digest, 'processing', len(pages)))
    try:
        destination.write_bytes(content)
        retrieval.add_chunks(document_id, filename, chunks)
        with db_session() as db:
            db.execute("UPDATE documents SET status='ready' WHERE id=?", (document_id,))
    except Exception as exc:
        log.exception('Failed to index PDF %s', document_id)
        # If cleanup fails we retain the record so recovery can remove lingering chunks.
        try:
            retrieval.remove_document(document_id)
            destination.unlink(missing_ok=True)
        except Exception:
            log.exception('Index cleanup incomplete for %s', document_id)
        with db_session() as db:
            db.execute("UPDATE documents SET status='failed', error='Indexing failed; remove and retry.' WHERE id=?", (document_id,))
        raise IndexingError('PDF indexing failed.') from exc
    return {'id': document_id, 'filename': filename, 'status': 'ready', 'pages': len(pages), 'chunks': len(chunks)}


def delete(document_id: str) -> None:
    with db_session() as db:
        if not db.execute('SELECT 1 FROM documents WHERE id=?', (document_id,)).fetchone():
            raise DocumentNotFoundError()
        db.execute("UPDATE documents SET status='deleting' WHERE id=?", (document_id,))
    # Individual deletion operations are idempotent; on failure the record remains 'deleting'.
    retrieval.remove_document(document_id)
    (get_settings().data_dir / 'uploads' / f'{document_id}.pdf').unlink(missing_ok=True)
    with db_session() as db:
        db.execute('DELETE FROM documents WHERE id=?', (document_id,))


def recover_interrupted() -> None:
    """Best-effort cleanup of interrupted indexing, failed uploads and deletion."""
    with db_session() as db:
        interrupted = [dict(row) for row in db.execute(
            "SELECT id,status FROM documents WHERE status IN ('processing','deleting','failed')")]
    for row in interrupted:
        try:
            retrieval.remove_document(row['id'])
            (get_settings().data_dir / 'uploads' / f"{row['id']}.pdf").unlink(missing_ok=True)
            with db_session() as db:
                if row['status'] == 'deleting':
                    db.execute('DELETE FROM documents WHERE id=?', (row['id'],))
                else:
                    db.execute("UPDATE documents SET status='failed',error='Interrupted indexing; delete and retry.' WHERE id=?", (row['id'],))
        except Exception:
            log.exception('Recovery failed for %s; will retry next startup', row['id'])
