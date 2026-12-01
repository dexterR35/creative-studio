import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from PIL import Image, ImageDraw
import pytest

from app.schemas import EditingVariations, Generation


def upload(client, image):
    data = io.BytesIO()
    image.save(data, format='PNG')
    response = client.post('/api/v1/assets', files={'file': ('reference.png', data.getvalue(), 'image/png')})
    assert response.status_code == 201
    return response.json()


def test_reference_schema_limits_and_supported_models():
    for model in ('qwen21', 'qwen21-full', 'flux3-klein', 'flux3-klein-base'):
        assert Generation(model=model, prompt='Make the object blue', reference_ids=['a'*32]).reference_ids == ['a'*32]
    for values in ({'model': 'z-image-turbo', 'reference_ids': ['a'*32]},
                   {'model': 'qwen21', 'reference_ids': ['../secret']},
                   {'model': 'qwen21', 'reference_ids': ['a'*32]*2},
                   {'model': 'qwen21', 'reference_ids': [character*32 for character in 'abcde']}):
        with pytest.raises(ValueError):
            Generation(prompt='Change the object', **values)


def test_reference_api_validates_all_images_before_queueing(client, monkeypatch):
    from app import main
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    queued = []
    monkeypatch.setattr(main.runtime, 'submit', lambda payload, kind='generation': queued.append(payload) or {'id': 'f'*32, 'payload': payload})
    body = {'model': 'qwen21', 'prompt': 'Make it blue', 'reference_ids': [source['id']]}
    assert client.post('/api/v1/generations', json=body).status_code == 202
    assert queued[0]['reference_ids'] == [source['id']]
    queued.clear()
    assert client.post('/api/v1/generations', json={**body, 'reference_ids': [source['id'], 'a'*32]}).status_code == 404
    assert not queued
    main.store.update('assets', source['id'], trashed_at='now')
    assert client.post('/api/v1/generations', json=body).status_code == 422
    assert not queued


@pytest.mark.parametrize('count,seed,expected', [(3, 123, [123, 124, 125]), (3, 4294967295, [4294967295, 0, 1]), (1, 42, [42]), (3, -1, [10, 11, 12])])
def test_variations_queue_distinct_seeds_with_one_source_and_mask(client, monkeypatch, count, seed, expected):
    from app import main
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    mask = upload(client, Image.new('L', (64, 64), 255))
    queued = []
    def submit(payload, kind):
        assert kind == 'editing'
        queued.append(payload)
        return {'id': str(len(queued)).zfill(32), 'payload': payload}
    monkeypatch.setattr(main.runtime, 'submit', submit)
    monkeypatch.setattr(main.secrets, 'randbelow', lambda limit: 10)
    response = client.post('/api/v1/editing/variations', json={'model': 'flux3-klein-base', 'prompt': 'Replace the object', 'asset_id': source['id'], 'mask_id': mask['id'], 'reference_ids': [source['id']], 'variations': count, 'seed': seed})
    assert response.status_code == 202, response.text
    assert [job['seed'] for job in queued] == expected
    assert all(job['asset_id'] == source['id'] and job['mask_id'] == mask['id'] and job['reference_ids'] == [source['id']] for job in queued)
    assert all(job['variation_group'] == response.json()['batch_id'] and job['steps'] == 50 and job['guidance'] == 3.5 for job in queued)
    assert [job['variation_index'] for job in queued] == list(range(1, count+1))
    assert 'variations' not in queued[0]


def test_invalid_variation_request_never_queues_partial_work(client, monkeypatch):
    from app import main
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    monkeypatch.setattr(main.runtime, 'submit', lambda *args: pytest.fail('Invalid inputs must be rejected before queueing'))
    base = {'prompt': 'Change it', 'asset_id': source['id'], 'mask_id': source['id']}
    for extra in ({'mask_id': None}, {'variations': 2}, {'model': 'z-image-turbo'}, {'reference_ids': ['a'*32]}):
        assert client.post('/api/v1/editing/variations', json={**base, **extra}).status_code in {404, 422}
    assert EditingVariations(prompt='Change the image', asset_id=source['id'], operation='image-to-image').mask_id is None




def test_partial_batch_is_cancelled_when_queue_fills(client, monkeypatch):
    from app import main
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    cancelled = []
    def submit(payload, kind):
        if payload['variation_index'] > 1:
            raise ValueError('Queue is full.')
        return {'id': 'c'*32}
    monkeypatch.setattr(main.runtime, 'submit', submit)
    monkeypatch.setattr(main.runtime, 'cancel', cancelled.append)
    response = client.post('/api/v1/editing/variations', json={'prompt': 'Change it', 'asset_id': source['id'], 'operation': 'image-to-image', 'variations': 3})
    assert response.status_code == 422
    assert cancelled == ['c'*32]










def test_masked_comfy_result_preserves_unselected_pixels(client):
    from app import main, comfy_adapter
    from types import SimpleNamespace
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    mask_image = Image.new('L', (64, 64), 0)
    ImageDraw.Draw(mask_image).rectangle((20, 20, 43, 43), fill=255)
    mask = upload(client, mask_image)
    id = 'a1'*16
    main.store.put('jobs', {'id': id, 'type': 'editing', 'status': 'running', 'payload': {}})
    worker = SimpleNamespace(store=main.store, check=lambda id: None)
    result = comfy_adapter.save_result(worker, id, {'model': 'qwen21', 'prompt': 'Add red', 'asset_id': source['id'], 'mask_id': mask['id'], 'feather': 8}, Image.new('RGB', (64, 64), 'red'))
    with Image.open(io.BytesIO(client.get(result['url']).content)) as image:
        alpha = image.getchannel('A')
        assert all(alpha.getpixel((x, y)) == 0 for y in range(64) for x in range(64) if mask_image.getpixel((x, y)) == 0)
        assert alpha.getpixel((32, 32)) > 0
    assert Image.open(io.BytesIO(client.get(source['url']).content)).convert('RGB').getpixel((0, 0)) == (0, 128, 0)
