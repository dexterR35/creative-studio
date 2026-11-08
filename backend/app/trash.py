"""Permanent deletion of Studio Trash and its app-managed media copies."""
import json
import re
import shutil
import zipfile

from fastapi import HTTPException


IDENTIFIER = re.compile(r'[a-f0-9]{32}')
ACTIVE = {'queued', 'running', 'cancelling'}


def owned_path(root, *parts):
    path = root.joinpath(*parts)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Trash cleanup path is outside Studio storage.')
    return path


def clean_document(document, asset_ids, job_ids):
    document = {**document, 'layers': [
        {**layer, 'mask_id': None} if layer.get('mask_id') in asset_ids else layer
        for layer in document.get('layers', []) if layer.get('asset_id') not in asset_ids
    ]}
    if document.get('generation_id') in job_ids:
        document['generation_id'] = None
    return document


def purge(store, documents, root):
    # Use the same lock order as document saves; no save can reintroduce deleted layers.
    with documents.lock, store.lock:
        jobs = store.all('jobs')
        removed_jobs = [j for j in jobs if j.get('trashed_at')]
        assets = [a for a in store.all('assets') if a.get('trashed_at')]
        videos = [v for v in store.all('videos') if v.get('trashed_at')]
        job_ids = {j['id'] for j in removed_jobs}
        asset_ids = {a['id'] for a in assets}
        video_ids = {v['id'] for v in videos}
        media_ids = asset_ids | video_ids
        if not job_ids and not media_ids:
            return {'jobs': 0, 'images': 0, 'videos': 0, 'kept': 0,
                    'documents': 0, 'asset_ids': [], 'job_ids': []}
        if any(not IDENTIFIER.fullmatch(id) for id in job_ids | media_ids):
            raise ValueError('Invalid record ID in Trash; no files were deleted.')
        related_jobs = {j['id'] for j in jobs
                        if set(IDENTIFIER.findall(json.dumps(j))) & (media_ids | job_ids)}
        if any(j.get('status') in ACTIVE and j['id'] in related_jobs for j in jobs):
            raise HTTPException(409, 'An active job uses an item in Trash. Wait for it to stop before emptying Trash.')

        files = []
        for id in asset_ids:
            files += [owned_path(root, 'assets', id + suffix) for suffix in ('.png', '.tmp')]
            files += [owned_path(root, 'assets', 'thumbs', id + suffix) for suffix in ('.webp', '.tmp')]
        for id in video_ids:
            files += [owned_path(root, 'assets', id + suffix) for suffix in ('.mp4', '.tmp')]
        files += [owned_path(root, 'logs', id + '.log') for id in job_ids]
        workdirs = [owned_path(root, 'temp', id) for id in related_jobs if IDENTIFIER.fullmatch(id)]

        changed_documents = {}
        for doc in store.all('documents'):
            cleaned = clean_document(doc, asset_ids, job_ids)
            if cleaned != doc:
                changed_documents[doc['id']] = cleaned
        histories = []
        for history in store.all('history'):
            cleaned = {**history, 'entries': [
                {**entry, 'document': clean_document(entry['document'], asset_ids, job_ids)}
                for entry in history.get('entries', [])
            ]}
            if cleaned != history:
                histories.append(cleaned)

        autosaves = []
        for path in (root / 'documents/autosaves').glob('*.json'):
            path = owned_path(root, 'documents/autosaves', path.name)
            doc = json.loads(path.read_text(encoding='utf-8'))
            cleaned = clean_document(doc, asset_ids, job_ids)
            if cleaned != doc:
                autosaves.append((path, cleaned))
        # These archives/exports are generated caches; regenerate on the next Save/Export.
        # Include archives of older document versions and deleted documents too.
        for path in (root / 'documents/projects').glob('*.aics'):
            path = owned_path(root, 'documents/projects', path.name)
            with zipfile.ZipFile(path) as archive:
                embedded = {name.removeprefix('assets/').removesuffix('.png')
                            for name in archive.namelist() if name.startswith('assets/')}
                metadata = ' '.join(archive.read(name).decode('utf-8') for name in
                                    ('document.json', 'metadata/generation_history.json') if name in archive.namelist())
                if embedded & asset_ids or set(IDENTIFIER.findall(metadata)) & job_ids:
                    files.append(path)
                    if IDENTIFIER.fullmatch(path.stem):
                        files += [owned_path(root, 'exports', p.name)
                                  for p in (root / 'exports').glob(path.stem + '.*')]
        affected_ids = set(changed_documents) | {h['id'] for h in histories} | {p.stem for p, _ in autosaves}
        for id in affected_ids:
            if not IDENTIFIER.fullmatch(id):
                raise ValueError('Invalid document ID; no files were deleted.')
            files += [owned_path(root, 'exports', p.name) for p in (root / 'exports').glob(id + '.*')]
            files += [owned_path(root, 'documents', folder, id + '.tmp')
                      for folder in ('autosaves', 'projects')]

        # Finish file removal before dropping Trash records, so a failed cleanup can be retried.
        # Every recursive target has already been resolved and checked against the storage root.
        for path in workdirs:
            if path.exists():
                shutil.rmtree(path)
        for path in files:
            path.unlink(missing_ok=True)
        for doc in changed_documents.values():
            store.put('documents', doc)
        for history in histories:
            store.put('history', history)
        for path, doc in autosaves:
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(doc), encoding='utf-8')
            temp.replace(path)
        for job in jobs:
            result = job.get('result')
            if job['id'] not in job_ids and result:
                if result.get('asset_id') in asset_ids or result.get('video_id') in video_ids:
                    store.update('jobs', job['id'], result=None)
                elif any(result.get(key) in asset_ids for key in ('mask_id', 'source_asset_id')):
                    cleaned = {**result}
                    for key in ('mask_id', 'source_asset_id'):
                        if cleaned.get(key) in asset_ids:
                            cleaned[key] = None
                    store.update('jobs', job['id'], result=cleaned)
        for kind, records in (('assets', assets), ('videos', videos), ('jobs', removed_jobs)):
            for record in records:
                store.delete(kind, record['id'])
        return {'jobs': len(job_ids), 'images': len(asset_ids), 'videos': len(video_ids), 'kept': 0,
                'documents': len(changed_documents), 'asset_ids': sorted(asset_ids), 'job_ids': sorted(job_ids)}
