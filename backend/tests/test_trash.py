import io
import json
from pathlib import Path

import pytest
from PIL import Image

from app.config import DATA
from app.schemas import Document, Layer, uid
from test_studio import wait_job

API = '/api/v1'


def make_image(client, prompt):
    job = client.post(API + '/generations', json={'model': 'diagnostic', 'prompt': prompt, 'width': 256, 'height': 256}).json()
    return wait_job(client, job['id'])


def test_empty_trash_deletes_project_images_and_all_recovery_copies(client):
    loose = make_image(client, 'Loose image')
    used = make_image(client, 'Image used by a project')
    used_asset = used['result']['asset_id']
    loose_asset = loose['result']['asset_id']
    kept = make_image(client, 'Keep this layer')
    kept_asset = kept['result']['asset_id']
    doc = Document(name='Project with trashed image', layers=[
        Layer(type='image', asset_id=used_asset, width=256, height=256),
        Layer(type='image', asset_id=kept_asset, mask_id=used_asset, width=256, height=256)])
    assert client.post(API + '/documents', json=doc.model_dump()).status_code == 201
    assert client.post(API + f'/documents/{doc.id}/save').status_code == 200
    output = io.BytesIO()
    Image.new('RGB', (256, 256)).save(output, format='PNG')
    assert client.post(API + f'/documents/{doc.id}/export', files={'file': ('render.png', output.getvalue(), 'image/png')}).status_code == 200
    assert client.get(API + f'/assets/{loose_asset}/thumb').status_code == 200
    assert (DATA / 'assets' / 'thumbs' / f'{loose_asset}.webp').exists()

    for job in (loose, used):
        assert client.delete(API + '/jobs/' + job['id']).status_code == 204
    result = client.delete(API + '/trash').json()
    assert result['jobs'] >= 2 and result['images'] >= 2 and result['kept'] == 0

    # The loose image is gone for good.
    assert not (DATA / 'assets' / f'{loose_asset}.png').exists()
    assert not (DATA / 'assets' / 'thumbs' / f'{loose_asset}.webp').exists()
    assert client.get(API + f'/assets/{loose_asset}/file').status_code == 404
    assert client.get(API + '/jobs/' + loose['id']).status_code == 404
    # Project layers, history and recovery must never bring the deleted image back.
    assert client.get(API + f'/assets/{used_asset}/file').status_code == 404
    saved = client.get(API + f'/documents/{doc.id}').json()
    assert len(saved['layers']) == 1 and saved['layers'][0]['asset_id'] == kept_asset
    assert saved['layers'][0]['mask_id'] is None
    assert used_asset not in json.dumps(client.get(API + f'/documents/{doc.id}/history').json())
    assert used_asset not in (DATA / 'documents/autosaves' / f'{doc.id}.json').read_text()
    assert not (DATA / 'documents/projects' / f'{doc.id}.aics').exists()
    assert not (DATA / 'exports' / f'{doc.id}.png').exists()
    assert client.post(API + f'/documents/{doc.id}/save').status_code == 200
    trash = client.get(API + '/trash').json()
    assert trash == {'jobs': [], 'assets': []}
    assert client.post(API + f'/assets/{used_asset}/restore').status_code == 404


def test_empty_trash_leaves_kept_images_alone(client):
    kept = make_image(client, 'Not in trash')
    client.delete(API + '/trash')
    assert client.get(API + f"/assets/{kept['result']['asset_id']}/file").status_code == 200
    assert client.get(API + '/jobs/' + kept['id']).status_code == 200


def test_thumbnails_are_small_webp(client):
    job = make_image(client, 'Thumbnail source')
    response = client.get(API + f"/assets/{job['result']['asset_id']}/thumb")
    assert response.status_code == 200 and response.headers['content-type'] == 'image/webp'
    assert client.get(API + '/assets/' + 'f' * 32 + '/thumb').status_code == 404


def test_empty_trash_removes_video_temp_outputs_and_job_logs(client):
    from app.main import store
    id = uid()
    store.put('jobs', {'id': id, 'type': 'video', 'status': 'completed', 'payload': {}, 'trashed_at': 'now'})
    store.put('videos', {'id': id, 'generation_id': id, 'trashed_at': 'now'})
    media = DATA / 'assets' / f'{id}.mp4'
    media.write_bytes(b'video')
    work = DATA / 'temp' / id
    work.mkdir(parents=True)
    (work / 'result.mp4').write_bytes(b'temporary video')
    log = DATA / 'logs' / f'{id}.log'
    log.write_text('job log')
    result = client.delete(API + '/trash').json()
    assert result['videos'] == 1
    assert not any(p.exists() for p in (media, work, log))
    assert store.get('videos', id) is None and store.get('jobs', id) is None
    assert client.delete(API + '/trash').json()['jobs'] == 0


def test_empty_trash_blocks_active_job_using_a_trashed_image(client):
    from app.main import store
    source = make_image(client, 'Input still in use')
    asset = source['result']['asset_id']
    active = uid()
    client.delete(API + '/jobs/' + source['id'])
    store.put('jobs', {'id': active, 'type': 'editing', 'status': 'running', 'payload': {'asset_id': asset}})
    try:
        assert client.delete(API + '/trash').status_code == 409
        assert (DATA / 'assets' / f'{asset}.png').exists()
        assert store.get('assets', asset).get('trashed_at')
    finally:
        store.delete('jobs', active)
    assert client.delete(API + '/trash').status_code == 200


def test_empty_trash_removes_related_completed_job_temp_copies(client):
    from app.main import store
    source = make_image(client, 'Historical input')
    asset = source['result']['asset_id']
    id = uid()
    store.put('jobs', {'id': id, 'type': 'editing', 'status': 'completed', 'payload': {'asset_id': asset},
                       'result': {'source_asset_id': asset, 'asset_id': uid()}})
    work = DATA / 'temp' / id
    work.mkdir(parents=True)
    (work / 'input.png').write_bytes(b'copy of input')
    client.delete(API + '/jobs/' + source['id'])
    assert client.delete(API + '/trash').status_code == 200
    assert not work.exists()
    assert store.get('jobs', id)['result']['source_asset_id'] is None
    assert store.get('jobs', id)['payload']['asset_id'] == asset  # Keep historical settings.


def test_failed_file_deletion_keeps_trash_records_for_retry(client, monkeypatch):
    from app.main import store
    job = make_image(client, 'Locked thumbnail')
    asset = job['result']['asset_id']
    client.get(API + f'/assets/{asset}/thumb')
    client.delete(API + '/jobs/' + job['id'])
    locked = DATA / 'assets/thumbs' / f'{asset}.webp'
    unlink = Path.unlink
    def fail_locked(path, *args, **kwargs):
        if path == locked:
            raise PermissionError('Thumbnail is locked')
        return unlink(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'unlink', fail_locked)
        with pytest.raises(PermissionError):
            client.delete(API + '/trash')
    assert store.get('jobs', job['id']) and store.get('assets', asset)
    assert client.delete(API + '/trash').status_code == 200
    assert not locked.exists() and store.get('assets', asset) is None


def test_invalid_trash_id_cannot_delete_outside_storage(client):
    from app.main import store
    id = '../../outside'
    store.put('assets', {'id': id, 'trashed_at': 'now'})
    try:
        assert client.delete(API + '/trash').status_code == 422
        assert store.get('assets', id)
    finally:
        store.delete('assets', id)
