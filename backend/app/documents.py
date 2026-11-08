import io
import json
import zipfile
from threading import RLock
from .config import DATA
from .schemas import Document, uid
from .assets import asset_path, import_image
from .storage import now

class Documents:
    def __init__(self, store):
        self.store = store
        self.lock = RLock()

    def validate_assets(self, doc):
        for layer in doc.layers:
            for id in (layer.asset_id, layer.mask_id):
                if id and not self.store.get('assets', id):
                    raise ValueError(f'Unknown asset: {id}')
            if layer.type == 'image' and not layer.asset_id:
                raise ValueError('Image layers require an asset.')

    def save(self, doc, label='Edit document'):
        with self.lock:
            self.validate_assets(doc)
            body = doc.model_dump()
            old = self.store.get('documents', doc.id)
            if old != body:
                history = self.store.get('history', doc.id) or {'id': doc.id, 'cursor': -1, 'entries': []}
                entries = history['entries'][:history['cursor'] + 1]
                entries.append({'label': label, 'timestamp': now(), 'document': body})
                history.update(entries=entries[-100:], cursor=min(len(entries), 100) - 1)
                self.store.put('history', history)
            self.store.put('documents', body)
            self.write_recovery(body)
            return body

    def write_recovery(self, doc):
        # Recovery file is replaced atomically; source image files remain immutable.
        path = DATA / 'documents/autosaves' / f'{doc["id"]}.json'
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(doc), encoding='utf-8')
        temp.replace(path)

    def travel(self, id, direction):
        with self.lock:
            history = self.store.get('history', id)
            if history is None:
                raise ValueError('Document history is empty.')
            cursor = history['cursor'] + direction
            if not 0 <= cursor < len(history['entries']):
                raise ValueError('No more history in that direction.')
            history['cursor'] = cursor
            doc = history['entries'][cursor]['document']
            self.store.put('history', history)
            self.store.put('documents', doc)
            self.write_recovery(doc)
            return doc

    def archive(self, id):
        doc = Document.model_validate(self.store.get('documents', id))
        path = DATA / 'documents/projects' / f'{id}.aics'
        temp = path.with_suffix('.tmp')
        ids = {v for l in doc.layers for v in (l.asset_id, l.mask_id) if v}
        with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('document.json', doc.model_dump_json())
            z.writestr('metadata/assets.json', json.dumps({id: self.store.get('assets', id) for id in ids}))
            generation_ids = {self.store.get('assets', id).get('generation_id') for id in ids}
            if doc.generation_id:
                generation_ids.add(doc.generation_id)
            z.writestr('metadata/generation_history.json', json.dumps([self.store.get('jobs', id) for id in generation_ids if id and self.store.get('jobs', id)]))
            for asset in ids:
                z.write(asset_path(self.store, asset), f'assets/{asset}.png')
        temp.replace(path)
        return path

    def open_archive(self, raw):
        if len(raw) > 100 * 1024 * 1024:
            raise ValueError('Projects are limited to 100 MB.')
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entries = z.infolist()
                if len(entries) > 410 or sum(x.file_size for x in entries) > 200 * 1024 * 1024:
                    raise ValueError('Project archive is too large.')
                if z.getinfo('document.json').file_size > 2 * 1024 * 1024:
                    raise ValueError('Document metadata is too large.')
                doc = Document.model_validate_json(z.read('document.json'))
                mapping = {}
                # Read exact known paths only; never extract archive paths to disk.
                for l in doc.layers:
                    for attr in ('asset_id', 'mask_id'):
                        id = getattr(l, attr)
                        if id:
                            if id not in mapping:
                                info = z.getinfo(f'assets/{id}.png')
                                if info.file_size > 30 * 1024 * 1024:
                                    raise ValueError('An embedded asset exceeds 30 MB.')
                                mapping[id] = import_image(self.store, z.read(info), 'Project asset')['id']
                            setattr(l, attr, mapping[id])
                doc.id = uid()
                return self.save(doc, 'Open native project')
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValueError('Invalid native project archive.') from exc
