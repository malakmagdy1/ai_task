import sqlite3
from contextlib import contextmanager
from app.core.config import get_settings


def connection():
    data_dir = get_settings().data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(data_dir / 'chatbot.db', timeout=30)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


@contextmanager
def db_session():
    db = connection()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize_database():
    with db_session() as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, filename TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL, pages INTEGER NOT NULL DEFAULT 0,
                error TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL, sources_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );
        ''')
        # After a forced shutdown, an incomplete upload must not be searched.
        db.execute("UPDATE documents SET status='failed', error='Interrupted during indexing; delete and re-upload.' WHERE status='processing'")
