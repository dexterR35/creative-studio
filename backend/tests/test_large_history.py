import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.runtime import Runtime
from app.schemas import uid
from app.storage import now


@pytest.fixture
def isolated_app(client, tmp_path, monkeypatch):
    from app import main, storage

    # Keep the large fixture out of the session-wide test database and worker.
    monkeypatch.setattr(storage, 'DATA', tmp_path)
    monkeypatch.setattr(storage, 'prepare_storage', lambda: (tmp_path / 'database').mkdir())
    store = storage.Store()
    runtime = Runtime(store)
    monkeypatch.setattr(main, 'store', store)
    monkeypatch.setattr(main, 'runtime', runtime)
    monkeypatch.setattr(main, 'DATA', tmp_path)
    monkeypatch.setattr(main, 'THUMBS', tmp_path / 'assets/thumbs')
    yield SimpleNamespace(main=main, store=store, runtime=runtime)
    runtime.close()
    store.engine.dispose()


def newer_records(store, kind, **fields):
    records = [{'id': uid(), **fields} for _ in range(500)]
    with store.engine.begin() as db:
        latest = db.execute(text('SELECT MAX(updated) FROM records WHERE kind=:kind'), {'kind': kind}).scalar()
        # Windows clock ticks can give the old record and this batch identical timestamps.
        updated = (datetime.fromisoformat(max(now(), latest or now())) + timedelta(microseconds=1)).isoformat()
        db.execute(text('INSERT INTO records(kind,id,body,updated) VALUES(:kind,:id,:body,:updated)'),
                   [{'kind': kind, 'id': record['id'], 'body': json.dumps(record), 'updated': updated}
                    for record in records])


@pytest.mark.parametrize('kind', ['assets', 'videos'])
def test_trash_and_restore_reach_outputs_beyond_recent_history(isolated_app, kind):
    main, store = isolated_app.main, isolated_app.store
    job_id, output_id = uid(), uid()
    store.put('jobs', {'id': job_id, 'type': 'generation', 'status': 'completed'})
    store.put(kind, {'id': output_id, 'generation_id': job_id})
    newer_records(store, kind)
    assert output_id not in {record['id'] for record in store.list(kind)}

    main.trash_job(job_id)
    assert store.get(kind, output_id)['trashed_by_job'] == job_id

    # More recent activity must not prevent restoring an older job's outputs.
    newer_records(store, kind)
    assert output_id not in {record['id'] for record in store.list(kind)}
    main.restore_job(job_id)
    restored = store.get(kind, output_id)
    assert restored['trashed_at'] is None
    assert restored['trashed_by_job'] is None
    assert store.get('jobs', job_id)['trashed_at'] is None
    assert len(main.assets() if kind == 'assets' else main.videos()) == 500


def test_trash_lists_older_jobs_and_standalone_assets(isolated_app):
    main, store = isolated_app.main, isolated_app.store
    job_id, asset_id = uid(), uid()
    store.put('jobs', {'id': job_id, 'type': 'generation', 'status': 'completed', 'trashed_at': now()})
    store.put('assets', {'id': asset_id, 'trashed_at': now()})
    newer_records(store, 'jobs', type='generation', status='completed', payload={})
    newer_records(store, 'assets')
    assert job_id not in {record['id'] for record in store.list('jobs')}
    assert asset_id not in {record['id'] for record in store.list('assets')}

    trash = main.trash()
    assert {record['id'] for record in trash['jobs']} == {job_id}
    assert {record['id'] for record in trash['assets']} == {asset_id}
    assert len(main.jobs()) == 500


def test_startup_recovers_interrupted_jobs_beyond_recent_history(isolated_app, monkeypatch):
    store, runtime = isolated_app.store, isolated_app.runtime
    interrupted = []
    for status in ('queued', 'running', 'cancelling'):
        job_id = uid()
        interrupted.append(job_id)
        store.put('jobs', {'id': job_id, 'type': 'generation', 'status': status})
    newer_records(store, 'jobs', type='generation', status='completed', payload={})
    assert not set(interrupted) & {record['id'] for record in store.list('jobs')}
    monkeypatch.setattr(runtime, 'run', lambda: None)

    runtime.start()
    for job_id in interrupted:
        recovered = store.get('jobs', job_id)
        if job_id == interrupted[0]:
            assert recovered['status'] == 'queued'
            assert runtime.queue.get_nowait() == job_id
        else:
            assert recovered['status'] == 'failed'
            assert recovered['stage'] == 'Interrupted by previous shutdown'
            assert recovered['completed_at']
    assert sum(record['status'] == 'completed' for record in store.all('jobs')) == 500


def test_install_reuses_pending_job_beyond_recent_history(isolated_app):
    main, store, runtime = isolated_app.main, isolated_app.store, isolated_app.runtime
    model_id = next(iter(main.CATALOG))
    pending = store.put('jobs', {'id': uid(), 'type': 'install', 'status': 'queued',
                                 'payload': {'model_id': model_id}})
    newer_records(store, 'jobs', type='generation', status='completed', payload={})
    assert pending['id'] not in {record['id'] for record in store.list('jobs')}

    assert main.install(model_id) == pending
    assert runtime.queue.empty()
    assert len(store.all('jobs')) == 501
