import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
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


@pytest.fixture
def conditioning(monkeypatch):
    path = Path(__file__).resolve().parents[2]/'scripts/reference_conditioning.py'
    spec = importlib.util.spec_from_file_location('test_reference_conditioning', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(from_numpy=lambda value: value))
    return module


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


def fixture_images(tmp_path):
    paths = []
    for name, color in [('source', 'red'), ('mask', 'white'), ('reference', 'blue')]:
        path = tmp_path/(name+'.png')
        Image.new('RGB', (32, 16), color).save(path)
        paths.append(str(path))
    return {'input_path': paths[0], 'mask_path': paths[1], 'reference_paths': paths[2:]}, {'width': 256, 'height': 512, 'prompt': 'Use a blue finish', 'negative_prompt': ''}


def test_reference_order_size_and_alpha(conditioning, tmp_path):
    request, payload = fixture_images(tmp_path)
    images = conditioning.reference_images(request, payload)
    assert images[0].shape == images[1].shape == (1, 512, 256, 3)
    assert np.allclose(images[0][0, 0, 0], [1, 0, 0])
    assert np.allclose(images[1][0, 0, 0], [1, 1, 1])
    assert np.allclose(images[2][0, 0, 0], [0, 0, 1])
    transparent = tmp_path/'transparent.png'
    Image.new('RGBA', (32, 32), (255, 0, 0, 0)).save(transparent)
    image = conditioning.reference_images({'reference_paths': [str(transparent)]}, payload)[0]
    assert np.allclose(image, 1)  # Vision receives transparent pixels over white, not black.


def test_qwen_receives_mask_and_additional_reference(conditioning, tmp_path, monkeypatch):
    request, payload = fixture_images(tmp_path)
    captured = {}
    def encode(*args, **kwargs):
        captured.update(prompt=args[1], **kwargs)
        return ['positive', 'negative', 'reference-sized latent']
    monkeypatch.setitem(sys.modules, 'comfy_extras.nodes_qwen', SimpleNamespace(TextEncodeQwenImage21=SimpleNamespace(execute=encode)))
    assert conditioning.encode_qwen_references(request, payload, 'clip', 'vae')[2] == 'reference-sized latent'
    assert list(captured['images']) == ['image_1', 'image_2', 'image_3']
    assert captured['resolution'] == 0 and captured['vae'] == 'vae'
    assert 'white regions' in captured['prompt'] and captured['prompt'].endswith(payload['prompt'])


def test_flux_attaches_references_to_positive_and_negative(conditioning, tmp_path, monkeypatch):
    request, payload = fixture_images(tmp_path)
    captured = {}
    monkeypatch.setitem(sys.modules, 'nodes', SimpleNamespace(CLIPTextEncode=lambda: SimpleNamespace(encode=lambda clip, prompt: [prompt])))
    def attach(positive, resolution, **kwargs):
        captured.update(positive=positive, resolution=resolution, **kwargs)
        return ['conditioned-positive', 'conditioned-negative', 'latent']
    monkeypatch.setitem(sys.modules, 'comfy_extras.nodes_edit_model', SimpleNamespace(ReferenceMultiLatent=SimpleNamespace(execute=attach)))
    assert conditioning.encode_flux_references(request, payload, 'clip', 'vae') == ('conditioned-positive', 'conditioned-negative')
    assert list(captured['images']) == ['image1', 'image2', 'image3']
    assert captured['negative'] == '' and captured['vae'] == 'vae'


def test_masked_native_result_never_changes_pixels_outside_selection(client, tmp_path, monkeypatch):
    from app import main, native_adapter
    source = upload(client, Image.new('RGB', (64, 64), 'green'))
    mask_image = Image.new('L', (64, 64), 0)
    ImageDraw.Draw(mask_image).rectangle((20, 20, 43, 43), fill=255)
    mask = upload(client, mask_image)
    interpreter = tmp_path/'venv/Scripts/python.exe'
    interpreter.parent.mkdir(parents=True)
    interpreter.write_bytes(b'test')
    monkeypatch.setattr(native_adapter, 'NATIVE_RUNTIME', tmp_path)
    monkeypatch.setattr(native_adapter, 'CATALOG', {'qwen21': {'artifacts': [], 'task': 'image', 'name': 'Qwen'}})
    captured = {}
    def launch(command, **kwargs):
        request = json.loads(Path(command[-1]).read_text(encoding='utf-8'))
        captured.update(request)
        Image.new('RGB', (256, 256), 'red').save(request['output_path'])
        Path(request['status_path']).write_text(json.dumps({'done': True}), encoding='utf-8')
        return SimpleNamespace(returncode=0, poll=lambda: 0)
    monkeypatch.setattr(native_adapter.subprocess, 'Popen', launch)
    worker = SimpleNamespace(store=main.store, unload=lambda: None, check=lambda id: None)
    main.store.put('jobs', {'id': 'a1'*16, 'type': 'editing', 'payload': {}, 'status': 'running'})
    result = native_adapter.run_native(worker, 'a1'*16, {'model': 'qwen21', 'prompt': 'Add red', 'asset_id': source['id'], 'mask_id': mask['id'], 'feather': 8, 'reference_ids': [source['id']]})
    assert len(captured['reference_paths']) == 1
    with Image.open(io.BytesIO(client.get(result['url']).content)) as image:
        alpha = np.asarray(image.getchannel('A'))
        assert np.all(alpha[np.asarray(mask_image) == 0] == 0)
        assert alpha[32, 32] > 0
    assert Image.open(io.BytesIO(client.get(source['url']).content)).convert('RGB').getpixel((0, 0)) == (0, 128, 0)
