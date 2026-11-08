import json
from datetime import datetime, timezone
from threading import RLock
from sqlalchemy import create_engine, text
from .config import DATA, prepare_storage

def now():
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self):
        prepare_storage()
        self.lock = RLock()
        self.engine = create_engine(f'sqlite:///{DATA / "database/studio.db"}', connect_args={'check_same_thread': False, 'timeout': 20})
        with self.engine.begin() as db:
            db.execute(text('PRAGMA journal_mode=WAL'))
            db.execute(text('CREATE TABLE IF NOT EXISTS records (kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, updated TEXT NOT NULL, PRIMARY KEY (kind,id))'))

    def put(self, kind, record):
        with self.lock, self.engine.begin() as db:
            db.execute(text('INSERT INTO records(kind,id,body,updated) VALUES(:kind,:id,:body,:updated) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body,updated=excluded.updated'), {'kind': kind, 'id': record['id'], 'body': json.dumps(record), 'updated': now()})
        return record

    def get(self, kind, id):
        with self.lock, self.engine.connect() as db:
            row = db.execute(text('SELECT body FROM records WHERE kind=:kind AND id=:id'), {'kind': kind, 'id': id}).first()
        return json.loads(row[0]) if row else None

    def list(self, kind):
        with self.lock, self.engine.connect() as db:
            rows = db.execute(text('SELECT body FROM records WHERE kind=:kind ORDER BY updated DESC LIMIT 500'), {'kind': kind})
            return [json.loads(row[0]) for row in rows]

    def all(self, kind):
        # Full saved history for analytics and maintenance; no display-page limit.
        with self.lock, self.engine.connect() as db:
            rows = db.execute(text('SELECT body FROM records WHERE kind=:kind'), {'kind': kind})
            return [json.loads(row[0]) for row in rows]

    def delete(self, kind, id):
        with self.lock, self.engine.begin() as db:
            db.execute(text('DELETE FROM records WHERE kind=:kind AND id=:id'), {'kind': kind, 'id': id})

    def update(self, kind, id, **values):
        with self.lock:
            record = self.get(kind, id)
            if record is None:
                raise KeyError(id)
            return self.put(kind, {**record, **values})
